"""Authentication & account management."""
from datetime import datetime, timezone, timedelta
from flask import Blueprint, g, request, current_app
from flask_jwt_extended import (
    create_access_token, create_refresh_token, jwt_required, get_jwt_identity,
    get_jwt,
)
from marshmallow import ValidationError
from app.extensions import db, bcrypt
from app.models import (
    User, ClientProfile, ArtisanProfile, ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN,
    RevokedToken,
)
from app.decorators import role_required
from app.schemas import RegisterSchema, LoginSchema, RefreshSchema, UserBasicSchema
from app.utils import success_response, error_response
from app.extensions import limiter

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

LOCKOUT_THRESHOLD = 5
LOCKOUT_MINUTES = 15


def _revoke(jti):
    if not jti:
        return
    if RevokedToken.query.filter_by(jti=jti).first() is None:
        db.session.add(RevokedToken(jti=jti))
        db.session.commit()


@bp.post("/register")
@limiter.limit("5 per minute")
def register():
    schema = RegisterSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    if User.query.filter_by(email=data["email"].lower()).first():
        return error_response(409, "An account with this email already exists.")
    if User.query.filter_by(phone=data["phone"]).first():
        return error_response(409, "An account with this phone number already exists.")

    # Admin accounts require a one-time registration code (prevents open admin spoofing)
    if data["role"] == ROLE_ADMIN:
        code = request.headers.get("X-Admin-Code") or (request.get_json(silent=True) or {}).get("admin_code")
        expected = current_app.config.get("ADMIN_REGISTRATION_CODE")
        if not expected or code != expected:
            return error_response(403, "A valid admin registration code is required.")

    user = User(
        email=data["email"].lower().strip(),
        phone=data["phone"].strip(),
        role=data["role"],
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.flush()

    if data["role"] == ROLE_ARTISAN:
        ap = ArtisanProfile(
            user_id=user.id,
            business_name=data.get("business_name") or f"{data['email']}'s Workshop",
            craft_category=data.get("craft_category") or "other",
            bio=data.get("bio"),
        )
        db.session.add(ap)
    elif data["role"] == ROLE_CLIENT:
        cp = ClientProfile(user_id=user.id, full_name=data.get("full_name") or "")
        db.session.add(cp)

    db.session.commit()

    access = create_access_token(identity=str(user.id))
    refresh = create_refresh_token(identity=str(user.id))
    return success_response(
        {
            "user": UserBasicSchema().dump(user),
            "access_token": access,
            "refresh_token": refresh,
            "token_type": "Bearer",
        },
        message="Registration successful.",
        status=201,
    )


@bp.post("/login")
@limiter.limit("10 per minute")
def login():
    schema = LoginSchema()
    try:
        data = schema.load(request.get_json(silent=True) or {})
    except ValidationError as e:
        return error_response(400, "Validation error.", e.messages)

    identifier = data["identifier"].strip().lower()
    user = User.query.filter(
        (User.email == identifier) | (User.phone == data["identifier"].strip())
    ).first()

    # Locked accounts are blocked before any password check (anti-brute-force).
    if user and user.is_locked:
        return error_response(423, "Account temporarily locked due to too many failed attempts. Try again later.")

    # Constant-ish response; don't reveal which field was wrong
    if not user or not user.check_password(data["password"]):
        if user and not user.is_locked:
            user.failed_login_count += 1
            if user.failed_login_count >= LOCKOUT_THRESHOLD:
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
            db.session.commit()
        return error_response(401, "Invalid credentials.")
    if not user.is_active:
        return error_response(403, "This account has been deactivated.")

    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = db.func.now()
    db.session.commit()

    access = create_access_token(identity=str(user.id))
    refresh = create_refresh_token(identity=str(user.id))
    return success_response(
        {
            "user": UserBasicSchema().dump(user),
            "access_token": access,
            "refresh_token": refresh,
            "token_type": "Bearer",
        },
        message="Login successful.",
    )


@bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    # Rotate: revoke the refresh token we just used, issue a fresh pair.
    _revoke(get_jwt().get("jti"))
    access = create_access_token(identity=user_id)
    refresh = create_refresh_token(identity=user_id)
    return success_response({"access_token": access, "refresh_token": refresh, "token_type": "Bearer"})


@bp.get("/me")
@role_required()
def me():
    user = g.current_user
    payload = {"user": UserBasicSchema().dump(user)}
    if user.role == ROLE_ARTISAN and user.artisan_profile:
        from app.schemas import ArtisanProfileFullSchema
        payload["profile"] = ArtisanProfileFullSchema().dump(user.artisan_profile)
    elif user.role == ROLE_CLIENT and user.client_profile:
        from app.schemas import ClientProfileSchema
        payload["profile"] = ClientProfileSchema().dump(user.client_profile)
    return success_response(payload)


@bp.post("/change-password")
@role_required()
def change_password():
    user = g.current_user
    body = request.get_json(silent=True) or {}
    old_pw = body.get("old_password")
    new_pw = body.get("new_password")
    if not old_pw or not new_pw:
        return error_response(400, "old_password and new_password are required.")
    if not user.check_password(old_pw):
        return error_response(400, "Current password is incorrect.")
    if len(new_pw) < 8:
        return error_response(400, "New password must be at least 8 characters.")
    user.set_password(new_pw)
    db.session.commit()
    return success_response(message="Password updated.")


@bp.post("/logout")
@role_required()
def logout():
    # Revoke the current access token; the client also discards its refresh token.
    _revoke(get_jwt().get("jti"))
    return success_response(message="Logged out.")
