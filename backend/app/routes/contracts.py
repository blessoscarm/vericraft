"""Project contracts with split labor/materials and milestone structure."""
import uuid
from flask import Blueprint, request, g
from marshmallow import ValidationError
from app.extensions import db
from app.models import (
    Contract, Milestone, User, ArtisanProfile, ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN,
    CONTRACT_AWAITING_ARTISAN, CONTRACT_AWAITING_FUNDING, CONTRACT_ACTIVE,
    CONTRACT_CANCELLED, VERIF_VERIFIED,
)
from app.decorators import role_required
from app.schemas import ContractCreateSchema, ContractSummarySchema, ContractDetailSchema
from app.utils import success_response, error_response, paginate

bp = Blueprint("contracts", __name__, url_prefix="/api/contracts")


def _gen_reference():
    return "VC-" + uuid.uuid4().hex[:10].upper()


@bp.post("")
@role_required(ROLE_CLIENT)
def create_contract():
    schema = ContractCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    artisan = User.query.filter_by(id=data["artisan_id"], role=ROLE_ARTISAN).first()
    if not artisan or not artisan.artisan_profile:
        return error_response(404, "Selected artisan does not exist.")
    if artisan.artisan_profile.verification_status != VERIF_VERIFIED:
        return error_response(400, "You can only hire verified artisans.")

    contract = Contract(
        reference=_gen_reference(),
        client_id=g.current_user.id,
        artisan_id=artisan.id,
        title=data["title"],
        description=data.get("description"),
        before_image_url=data.get("before_image_url"),
        before_image_lat=data.get("before_image_lat"),
        before_image_lng=data.get("before_image_lng"),
        status=CONTRACT_AWAITING_ARTISAN,
    )
    total_labor = 0
    total_materials = 0
    for i, m in enumerate(data["milestones"], start=1):
        ms = Milestone(
            contract=contract,
            position=i,
            title=m["title"],
            description=m.get("description"),
            labor_amount=m["labor_amount"],
            materials_amount=m["materials_amount"],
        )
        total_labor += float(m["labor_amount"])
        total_materials += float(m["materials_amount"])
        db.session.add(ms)
    contract.total_labor = total_labor
    contract.total_materials = total_materials
    db.session.add(contract)
    db.session.commit()

    return success_response(
        ContractDetailSchema().dump(contract),
        message="Contract created. Awaiting artisan acceptance.",
        status=201,
    )


@bp.get("")
@role_required(ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN)
def list_contracts():
    user = g.current_user
    q = Contract.query
    if user.role == ROLE_CLIENT:
        q = q.filter(Contract.client_id == user.id)
    elif user.role == ROLE_ARTISAN:
        q = q.filter(Contract.artisan_id == user.id)
    # admins see all
    status = request.args.get("status")
    if status:
        q = q.filter(Contract.status == status)
    q = q.order_by(Contract.created_at.desc())
    result = paginate(q, ContractSummarySchema)
    Contract.attach_finances(result["items"])
    return success_response(result["items"], meta=result["meta"])


@bp.get("/<int:contract_id>")
@role_required(ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN)
def get_contract(contract_id):
    contract = Contract.query.get_or_404(contract_id)
    user = g.current_user
    if user.role != ROLE_ADMIN and user.id not in (contract.client_id, contract.artisan_id):
        return error_response(403, "You are not a party to this contract.")
    Contract.attach_finances([contract])
    return success_response(ContractDetailSchema().dump(contract))


@bp.patch("/<int:contract_id>/accept")
@role_required(ROLE_ARTISAN)
def accept_contract(contract_id):
    contract = Contract.query.get_or_404(contract_id)
    if contract.artisan_id != g.current_user.id:
        return error_response(403, "This contract is not assigned to you.")
    if contract.status != CONTRACT_AWAITING_ARTISAN:
        return error_response(400, "Contract is no longer awaiting acceptance.")
    contract.status = CONTRACT_AWAITING_FUNDING
    contract.accepted_at = db.func.now()
    db.session.commit()
    return success_response(ContractDetailSchema().dump(contract),
                            message="Contract accepted. Client can now fund escrow.")


@bp.patch("/<int:contract_id>/cancel")
@role_required(ROLE_CLIENT, ROLE_ARTISAN)
def cancel_contract(contract_id):
    contract = Contract.query.get_or_404(contract_id)
    user = g.current_user
    if user.id not in (contract.client_id, contract.artisan_id):
        return error_response(403, "You are not a party to this contract.")
    if contract.status in (CONTRACT_ACTIVE, ):
        return error_response(400, "Active contracts cannot be cancelled directly. Open a dispute instead.")
    if contract.status in (CONTRACT_AWAITING_ARTISAN, CONTRACT_AWAITING_FUNDING):
        contract.status = CONTRACT_CANCELLED
        db.session.commit()
        return success_response(ContractDetailSchema().dump(contract),
                                message="Contract cancelled.")
    return error_response(400, "This contract cannot be cancelled in its current state.")
