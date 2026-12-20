"""Identity verification (NIN / BVN / address) for artisans."""
from flask import Blueprint, request, g
from marshmallow import ValidationError
from app.extensions import db
from app.models import ArtisanProfile, ROLE_ARTISAN, VERIF_VERIFIED, VERIF_REJECTED, VERIF_UNVERIFIED, VERIF_PENDING
from app.decorators import role_required
from app.schemas import VerificationSubmitSchema, ArtisanProfileFullSchema
from app.services.verification import verify_identity
from app.utils import success_response, error_response

bp = Blueprint("verification", __name__, url_prefix="/api/verification")


@bp.post("/submit")
@role_required(ROLE_ARTISAN)
def submit_verification():
    schema = VerificationSubmitSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    ap = g.current_user.artisan_profile
    if not ap:
        ap = ArtisanProfile(user_id=g.current_user.id)
        db.session.add(ap)

    # Verify identity via KYC provider (simulated in dev)
    result = verify_identity(data["nin"], data["bvn"], g.current_user.email)
    if not result["success"]:
        ap.verification_status = VERIF_REJECTED
        ap.verification_note = result["message"]
        db.session.commit()
        return error_response(422, result["message"])

    # Store encrypted identity + update profile. The artisan is now queued for
    # admin review — the admin endpoint flips verification_status to 'verified'.
    ap.nin = data["nin"]
    ap.bvn = data["bvn"]
    ap.address = data["address"]
    ap.city = data["city"]
    ap.state = data["state"]
    ap.verification_status = VERIF_PENDING
    ap.verification_note = "Submitted via " + result.get("provider", "provider") + "; awaiting admin review."
    if data.get("business_name"):
        ap.business_name = data["business_name"]
    if data.get("craft_category"):
        ap.craft_category = data["craft_category"]
    if data.get("bio"):
        ap.bio = data["bio"]
    db.session.commit()

    return success_response(
        ArtisanProfileFullSchema().dump(ap),
        message="Identity submitted. An admin will review and verify your account.",
    )


@bp.get("/me")
@role_required(ROLE_ARTISAN)
def my_verification():
    ap = g.current_user.artisan_profile
    if not ap:
        return error_response(404, "Artisan profile not found.")
    return success_response(ArtisanProfileFullSchema().dump(ap))
