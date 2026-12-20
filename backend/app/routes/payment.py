"""Payment webhooks + client-side verification callback (Paystack)."""
import hashlib
import hmac
from flask import Blueprint, request, current_app
from app.extensions import db
from app.models import (
    EscrowTransaction, EscrowAuditLog, Contract, ESCROW_PENDING, ESCROW_SUCCESS,
    CONTRACT_AWAITING_FUNDING, CONTRACT_ACTIVE,
)
from app.services.payment import verify_payment
from app.utils import success_response, error_response

bp = Blueprint("payment", __name__, url_prefix="/api/payments")


def _activate_if_funded(contract):
    if contract.status == CONTRACT_AWAITING_FUNDING and \
       contract.escrow_balance() >= round(contract.total_cost, 2):
        contract.status = CONTRACT_ACTIVE
        contract.funded_at = db.func.now()
        EscrowAuditLog.record(
            contract_id=contract.id, action="activated",
            detail="Escrow fully funded via gateway; contract activated.",
        )
        return True
    return False


def _verify_signature(secret, raw_body, signature):
    if not secret or not signature:
        return False
    digest = hmac.new(secret.encode(), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(digest, signature)


@bp.post("/webhook")
def paystack_webhook():
    secret = current_app.config.get("PAYSTACK_WEBHOOK_SECRET")
    simulation = current_app.config.get("PAYMENT_SIMULATION", True)

    # FAIL-CLOSED: in production the webhook MUST be signed. If a secret is
    # configured we require a valid signature; if it is configured-but-missing
    # we refuse to trust the payload rather than silently accepting it.
    if not simulation:
        if not secret:
            current_app.logger.error("Paystack webhook secret not configured in production.")
            return error_response(500, "Webhook verification not configured.")
        signature = request.headers.get("x-paystack-signature")
        if not _verify_signature(secret, request.get_data(), signature):
            return error_response(401, "Invalid signature.")

    payload = request.get_json(silent=True) or {}
    event = payload.get("event")
    data = payload.get("data", {})
    if event == "charge.success":
        reference = data.get("reference")
        txn = EscrowTransaction.query.filter_by(reference=reference).first()
        if txn and txn.status == ESCROW_PENDING:
            # Verify the amount actually paid matches the expected amount.
            if not simulation:
                paid = (data.get("amount") or 0) / 100.0  # Paystack sends kobo
                if abs(paid - float(txn.amount)) > 0.01:
                    txn.status = ESCROW_FAILED
                    EscrowAuditLog.record(
                        contract_id=txn.contract_id, action="failed",
                        amount=float(txn.amount), transaction_id=txn.id,
                        detail="Webhook amount mismatch; expected vs paid.",
                    )
                    db.session.commit()
                    return success_response(message="Amount mismatch; marked failed.")
            txn.status = ESCROW_SUCCESS
            EscrowAuditLog.record(
                contract_id=txn.contract_id, action="funded", amount=float(txn.amount),
                transaction_id=txn.id, detail="Escrow funding confirmed via gateway webhook.",
            )
            _activate_if_funded(txn.contract)
            db.session.commit()
    return success_response(message="ok")


@bp.get("/verify")
def verify_callback():
    reference = request.args.get("ref")
    if not reference:
        return error_response(400, "Missing reference.")
    txn = EscrowTransaction.query.filter_by(reference=reference).first()
    if not txn:
        return error_response(404, "Transaction not found.")
    if txn.status == ESCROW_PENDING:
        result = verify_payment(reference, float(txn.amount))
        if result.get("status") == "success":
            txn.status = ESCROW_SUCCESS
            _activate_if_funded(txn.contract)
            db.session.commit()
            return success_response(message="Payment confirmed.")
        return error_response(402, "Payment not successful.")
    return success_response(message="Transaction already confirmed.")
