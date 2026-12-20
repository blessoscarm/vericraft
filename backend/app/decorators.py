"""Auth & role guards."""
from functools import wraps
from flask import g
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.utils import error_response
from app.extensions import db
from app.models import User


def role_required(*roles):
    """Allow only users whose role is in `roles`. Injects g.current_user."""

    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user_id = get_jwt_identity()
            user = db.session.get(User, user_id)
            if not user or not user.is_active:
                return error_response(401, "Account is inactive or does not exist.")
            if roles and user.role not in roles:
                return error_response(403, "You do not have permission for this action.")
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_current_user():
    return getattr(g, "current_user", None)
