from app.routes.auth import bp as auth_bp
from app.routes.artisans import bp as artisans_bp
from app.routes.verification import bp as verification_bp
from app.routes.contracts import bp as contracts_bp
from app.routes.milestones import bp as milestones_bp
from app.routes.escrow import bp as escrow_bp
from app.routes.variations import bp as variations_bp
from app.routes.upload import bp as upload_bp
from app.routes.admin import bp as admin_bp
from app.routes.payment import bp as payment_bp

__all__ = [
    "auth_bp", "artisans_bp", "verification_bp", "contracts_bp", "milestones_bp",
    "escrow_bp", "variations_bp", "upload_bp", "admin_bp", "payment_bp",
]
