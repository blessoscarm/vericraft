"""Fair Variation Orders (inflation / material price changes)."""
from flask import Blueprint, request, g
from marshmallow import ValidationError
from app.extensions import db
from app.models import (
    Contract, VariationOrder, ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN,
    CONTRACT_ACTIVE, VAR_PENDING, VAR_APPROVED,
)
from app.decorators import role_required
from app.schemas import VariationCreateSchema, VariationResolveSchema, VariationOrderSchema, ContractDetailSchema
from app.utils import success_response, error_response

bp = Blueprint("variations", __name__, url_prefix="/api/variations")


@bp.post("")
@role_required(ROLE_ARTISAN)
def create_variation():
    schema = VariationCreateSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    contract = Contract.query.get_or_404(data["contract_id"])
    if contract.artisan_id != g.current_user.id:
        return error_response(403, "Only the assigned artisan can raise a variation.")
    if contract.status != CONTRACT_ACTIVE:
        return error_response(400, "Variations can only be raised on active contracts.")

    vo = VariationOrder(
        contract_id=contract.id,
        milestone_id=data.get("milestone_id"),
        reason=data["reason"],
        additional_labor=data["additional_labor"],
        additional_materials=data["additional_materials"],
        supplier_invoice_url=data.get("supplier_invoice_url"),
        status=VAR_PENDING,
    )
    db.session.add(vo)
    db.session.commit()
    return success_response(VariationOrderSchema().dump(vo),
                            message="Variation request sent to client.", status=201)


@bp.post("/<int:variation_id>/resolve")
@role_required(ROLE_CLIENT)
def resolve_variation(variation_id):
    vo = VariationOrder.query.get_or_404(variation_id)
    contract = vo.contract
    if contract.client_id != g.current_user.id:
        return error_response(403, "Only the client can resolve this variation.")
    if vo.status != VAR_PENDING:
        return error_response(400, "This variation has already been resolved.")

    schema = VariationResolveSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    vo.resolution = data["resolution"]
    vo.status = VAR_APPROVED
    vo.resolved_at = db.func.now()
    vo.resolved_by = g.current_user.id
    vo.resolution_note = data.get("note")

    add_labor = float(vo.additional_labor)
    add_materials = float(vo.additional_materials)
    if data["resolution"] == "topup":
        contract.total_labor = float(contract.total_labor) + add_labor
        contract.total_materials = float(contract.total_materials) + add_materials
        msg = (
            f"Top-up approved. Please fund an extra ₦{add_labor + add_materials:,.2f} "
            f"into escrow to continue."
        )
    else:  # supply
        contract.total_labor = float(contract.total_labor) + add_labor
        msg = (
            f"Client to supply materials (₦{add_materials:,.2f}). "
            f"Escrow labour top-up of ₦{add_labor:,.2f} still required."
        )
    db.session.commit()
    return success_response(ContractDetailSchema().dump(contract), message=msg)
