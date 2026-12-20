"""Milestone proof-of-work submission and client approval / release."""
import uuid
from flask import Blueprint, request, g
from marshmallow import ValidationError
from app.extensions import db
from app.models import (
    Contract, Milestone, EscrowTransaction, EscrowAuditLog, ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN,
    CONTRACT_ACTIVE, CONTRACT_COMPLETED, MILESTONE_PENDING, MILESTONE_SUBMITTED,
    MILESTONE_APPROVED, MILESTONE_REJECTED, ESCROW_RELEASE, ESCROW_SUCCESS,
)
from app.decorators import role_required
from app.schemas import ProofSubmitSchema, MilestoneReviewSchema, MilestoneSchema, ContractDetailSchema
from app.services.payment import disburse_to_artisan
from app.utils import success_response, error_response

bp = Blueprint("milestones", __name__, url_prefix="/api/contracts")


def _get_milestone(contract_id, milestone_id, require_active=True):
    contract = Contract.query.get_or_404(contract_id)
    milestone = Milestone.query.get_or_404(milestone_id)
    if milestone.contract_id != contract.id:
        return None, None, error_response(404, "Milestone does not belong to this contract.")
    if require_active and contract.status != CONTRACT_ACTIVE:
        return None, None, error_response(400, "Contract is not active.")
    return contract, milestone, None


@bp.post("/<int:contract_id>/milestones/<int:milestone_id>/proof")
@role_required(ROLE_ARTISAN)
def submit_proof(contract_id, milestone_id):
    contract, milestone, err = _get_milestone(contract_id, milestone_id)
    if err:
        return err
    if contract.artisan_id != g.current_user.id:
        return error_response(403, "Only the assigned artisan can submit proof.")
    if milestone.status not in (MILESTONE_PENDING, MILESTONE_REJECTED, MILESTONE_SUBMITTED):
        return error_response(400, "This milestone cannot accept new proof.")

    schema = ProofSubmitSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    milestone.proof_url = data["proof_url"]
    milestone.proof_lat = data.get("proof_lat")
    milestone.proof_lng = data.get("proof_lng")
    milestone.proof_submitted_at = db.func.now()
    milestone.status = MILESTONE_SUBMITTED
    db.session.commit()
    return success_response(MilestoneSchema().dump(milestone),
                            message="Proof submitted. Awaiting client approval.")


@bp.post("/<int:contract_id>/milestones/<int:milestone_id>/approve")
@role_required(ROLE_CLIENT)
def approve_milestone(contract_id, milestone_id):
    contract, milestone, err = _get_milestone(contract_id, milestone_id)
    if err:
        return err
    if contract.client_id != g.current_user.id:
        return error_response(403, "Only the client can approve milestones.")
    if milestone.status != MILESTONE_SUBMITTED:
        return error_response(400, "Milestone must be submitted before approval.")

    release_amount = float(milestone.labor_amount) + float(milestone.materials_amount)
    if contract.escrow_balance() < round(release_amount, 2):
        return error_response(
            400,
            "Insufficient escrow balance to release this milestone. Fund the escrow or approve a variation top-up.",
        )

    ref = "VC-REL-" + uuid.uuid4().hex[:10].upper()
    payout = disburse_to_artisan(contract.artisan.artisan_profile, release_amount, ref)
    txn = EscrowTransaction(
        contract_id=contract.id,
        type=ESCROW_RELEASE,
        amount=release_amount,
        reference=ref,
        status=ESCROW_SUCCESS,
        gateway=payout.get("provider"),
        initiated_by=g.current_user.id,
        meta={"milestone_id": milestone.id, "simulated": payout.get("simulated", False)},
    )
    db.session.add(txn)
    EscrowAuditLog.record(
        contract_id=contract.id, action="released", amount=release_amount,
        actor_id=g.current_user.id, transaction_id=txn.id,
        detail=f"Milestone {milestone.id} approved; payout to artisan.",
    )
    milestone.status = MILESTONE_APPROVED
    milestone.approved_at = db.func.now()
    milestone.client_note = (request.get_json(silent=True) or {}).get("note")
    db.session.commit()

    # Auto-complete contract when every milestone is approved
    if all(m.status == MILESTONE_APPROVED for m in contract.milestones):
        contract.status = CONTRACT_COMPLETED
        contract.completed_at = db.func.now()
        db.session.commit()

    return success_response(
        ContractDetailSchema().dump(contract),
        message=f"Milestone approved. ₦{release_amount:,.2f} released to artisan.",
    )


@bp.post("/<int:contract_id>/milestones/<int:milestone_id>/reject")
@role_required(ROLE_CLIENT)
def reject_milestone(contract_id, milestone_id):
    contract, milestone, err = _get_milestone(contract_id, milestone_id)
    if err:
        return err
    if contract.client_id != g.current_user.id:
        return error_response(403, "Only the client can review milestones.")
    if milestone.status != MILESTONE_SUBMITTED:
        return error_response(400, "Only submitted milestones can be rejected.")

    schema = MilestoneReviewSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    milestone.status = MILESTONE_REJECTED
    milestone.rejected_at = db.func.now()
    milestone.client_note = data.get("note")
    db.session.commit()
    return success_response(MilestoneSchema().dump(milestone),
                            message="Milestone rejected. Artisan can resubmit proof.")
