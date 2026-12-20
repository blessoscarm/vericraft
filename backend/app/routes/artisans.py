"""Public artisan discovery + artisan self-service profile."""
from flask import Blueprint, request, g
from marshmallow import ValidationError
from app.extensions import db
from app.models import (
    User, ArtisanProfile, PortfolioItem, ROLE_ARTISAN, VERIF_VERIFIED, CRAFT_CHOICES,
)
from app.decorators import role_required
from app.schemas import (
    ArtisanProfilePublicSchema, ArtisanProfileFullSchema, PortfolioItemSchema,
)
from app.utils import success_response, error_response, paginate

bp = Blueprint("artisans", __name__, url_prefix="/api/artisans")


@bp.get("")
def list_artisans():
    q = ArtisanProfile.query
    craft = request.args.get("craft_category")
    if craft:
        if craft not in CRAFT_CHOICES:
            return error_response(400, "Invalid craft_category.")
        q = q.filter(ArtisanProfile.craft_category == craft)
    if request.args.get("verified") == "true":
        q = q.filter(ArtisanProfile.verification_status == VERIF_VERIFIED)
    city = request.args.get("city")
    if city:
        q = q.filter(ArtisanProfile.city.ilike(f"%{city}%"))
    state = request.args.get("state")
    if state:
        q = q.filter(ArtisanProfile.state.ilike(f"%{state}%"))
    search = request.args.get("search")
    if search:
        like = f"%{search}%"
        q = q.filter(
            (ArtisanProfile.business_name.ilike(like)) | (ArtisanProfile.bio.ilike(like))
        )
    q = q.order_by(ArtisanProfile.average_rating.desc())
    result = paginate(q, ArtisanProfilePublicSchema)
    return success_response(result["items"], meta=result["meta"])


@bp.get("/me")
@role_required(ROLE_ARTISAN)
def my_profile():
    ap = g.current_user.artisan_profile
    if not ap:
        return error_response(404, "Artisan profile not found.")
    return success_response(ArtisanProfileFullSchema().dump(ap))


@bp.get("/<int:artisan_id>")
def get_artisan(artisan_id):
    # artisan_id is the user id (canonical artisan identifier)
    ap = ArtisanProfile.query.filter_by(user_id=artisan_id).first_or_404()
    return success_response(ArtisanProfilePublicSchema().dump(ap))


@bp.post("/me/portfolio")
@role_required(ROLE_ARTISAN)
def add_portfolio():
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "").strip()
    if not title or len(title) < 2:
        return error_response(400, "A portfolio title of at least 2 characters is required.")
    ap = g.current_user.artisan_profile
    item = PortfolioItem(
        artisan_id=ap.id,
        title=title,
        description=body.get("description"),
        image_url=body.get("image_url"),
    )
    db.session.add(item)
    db.session.commit()
    return success_response(
        PortfolioItemSchema().dump(item), message="Portfolio item added.", status=201
    )
