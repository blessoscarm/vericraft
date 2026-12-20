"""Admin controls: verification review, platform stats."""
from flask import Blueprint, request, g
from app.extensions import db
from app.models import (
    ArtisanProfile, User, Contract, VERIF_PENDING, VERIF_VERIFIED, VERIF_REJECTED,
    VERIF_UNVERIFIED, ROLE_ADMIN,
)
from app.decorators import role_required
from app.schemas import ArtisanProfileFullSchema, ArtisanProfilePublicSchema
from app.utils import success_response, error_response, paginate

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@bp.get("/artisans")
@role_required(ROLE_ADMIN)
def list_artisans():
    status = request.args.get("status", VERIF_PENDING)
    q = ArtisanProfile.query.filter(ArtisanProfile.verification_status == status)
    q = q.order_by(ArtisanProfile.created_at.desc())
    result = paginate(q, ArtisanProfileFullSchema)
    return success_response(result["items"], meta=result["meta"])


@bp.patch("/artisans/<int:artisan_id>/verify")
@role_required(ROLE_ADMIN)
def verify_artisan(artisan_id):
    # artisan_id is the user id (canonical artisan identifier)
    ap = ArtisanProfile.query.filter_by(user_id=artisan_id).first_or_404()
    body = request.get_json(silent=True) or {}
    decision = body.get("status")
    if decision not in (VERIF_VERIFIED, VERIF_REJECTED):
        return error_response(400, "status must be 'verified' or 'rejected'.")
    ap.verification_status = decision
    ap.verification_note = body.get("note")
    if decision == VERIF_VERIFIED:
        # Admin override confirms identity checks
        ap.nin_verified = True
        ap.bvn_verified = True
        ap.address_verified = True
    db.session.commit()
    return success_response(ArtisanProfileFullSchema().dump(ap),
                            message=f"Artisan {decision}.")


@bp.get("/stats")
@role_required(ROLE_ADMIN)
def stats():
    from sqlalchemy import func
    total_users = db.session.query(func.count(User.id)).scalar()
    artisans = db.session.query(func.count(ArtisanProfile.id)).scalar()
    verified = db.session.query(func.count(ArtisanProfile.id)).filter(
        ArtisanProfile.verification_status == VERIF_VERIFIED).scalar()
    pending = db.session.query(func.count(ArtisanProfile.id)).filter(
        ArtisanProfile.verification_status == VERIF_PENDING).scalar()
    contracts = db.session.query(func.count(Contract.id)).scalar()
    return success_response({
        "users": total_users,
        "artisans": artisans,
        "verified_artisans": verified,
        "pending_verification": pending,
        "contracts": contracts,
    })
