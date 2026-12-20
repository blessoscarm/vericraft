"""Escrow funding, balance, and history."""
import uuid
from flask import Blueprint, request, g, current_app
from marshmallow import ValidationError
from app.extensions import db
from app.models import (
    Contract, EscrowTransaction, EscrowAuditLog, ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN,
    CONTRACT_AWAITING_FUNDING, CONTRACT_ACTIVE, ESCROW_FUNDING, ESCROW_SUCCESS,
    ESCROW_PENDING,
)
from app.decorators import role_required
from app.schemas import FundEscrowSchema, ContractDetailSchema, EscrowTransactionSchema
from app.services.payment import initialize_escrow_payment, verify_payment
from app.utils import success_response, error_response

bp = Blueprint("escrow", __name__, url_prefix="/api/escrow")


@bp.post("/<int:contract_id>/fund")
@role_required(ROLE_CLIENT)
def fund_escrow(contract_id):
    contract = Contract.query.get_or_404(contract_id)
    if contract.client_id != g.current_user.id:
        return error_response(403, "Only the client can fund this escrow.")
    if contract.status not in (CONTRACT_AWAITING_FUNDING, CONTRACT_ACTIVE):
        return error_response(400, "Contract must be accepted by the artisan before funding.")

    schema = FundEscrowSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    amount = float(data["amount"])
    milestone_id = data.get("milestone_id")

    reference = "VC-FUND-" + uuid.uuid4().hex[:10].upper()
    simulated = current_app.config.get("PAYMENT_SIMULATION", True)

    if simulated or not current_app.config.get("PAYSTACK_SECRET_KEY"):
        # Demo / simulation: mark funded immediately.
        txn = EscrowTransaction(
            contract_id=contract.id, type=ESCROW_FUNDING, amount=amount,
            reference=reference, status=ESCROW_SUCCESS, gateway="simulation",
            initiated_by=g.current_user.id, meta={"milestone_id": milestone_id, "simulated": True},
        )
        db.session.add(txn)
        EscrowAuditLog.record(
            contract_id=contract.id, action="funded", amount=amount,
            actor_id=g.current_user.id, transaction_id=txn.id,
            detail="Escrow funding (simulation).",
        )
        _maybe_activate(contract)
        db.session.commit()
        return success_response(
            {"contract": ContractDetailSchema().dump(contract),
             "transaction": EscrowTransactionSchema().dump(txn)},
            message=f"Escrow funded with ₦{amount:,.2f}.",
        )

    # Real gateway: create a pending transaction and hand back the pay URL.
    txn = EscrowTransaction(
        contract_id=contract.id, type=ESCROW_FUNDING, amount=amount,
        reference=reference, status=ESCROW_PENDING,
        gateway=current_app.config.get("PAYMENT_PROVIDER", "paystack"),
        initiated_by=g.current_user.id, meta={"milestone_id": milestone_id},
    )
    db.session.add(txn)
    EscrowAuditLog.record(
        contract_id=contract.id, action="funded_pending", amount=amount,
        actor_id=g.current_user.id, transaction_id=txn.id,
        detail="Escrow funding initiated via payment gateway.",
    )
    db.session.commit()
    pay = initialize_escrow_payment(
        contract.reference, g.current_user.email, amount,
        metadata={"contract_id": contract.id, "reference": reference},
        callback_url=f"{current_app.config.get('FRONTEND_URL','')}/payments/verify?ref={reference}",
    )
    return success_response(
        {"reference": reference, "authorization_url": pay.get("authorization_url"),
         "transaction_id": txn.id},
        message="Redirect to payment to complete funding.",
    )


@bp.get("/<int:contract_id>")
@role_required(ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN)
def escrow_status(contract_id):
    contract = Contract.query.get_or_404(contract_id)
    user = g.current_user
    if user.role != ROLE_ADMIN and user.id not in (contract.client_id, contract.artisan_id):
        return error_response(403, "You are not a party to this contract.")
    Contract.attach_finances([contract])
    return success_response({
        "reference": contract.reference,
        "status": contract.status,
        "total_cost": str(contract.total_cost),
        "funded_amount": str(contract.funded_amount()),
        "released_amount": str(contract.released_amount()),
        "escrow_balance": str(contract.escrow_balance()),
        "history": EscrowTransactionSchema().dump(contract.escrow, many=True),
    })


def _maybe_activate(contract):
    if contract.status == CONTRACT_AWAITING_FUNDING and \
       contract.escrow_balance() >= round(contract.total_cost, 2):
        contract.status = CONTRACT_ACTIVE
        contract.funded_at = db.func.now()
        EscrowAuditLog.record(
            contract_id=contract.id, action="activated",
            detail="Escrow fully funded; contract activated.",
        )
