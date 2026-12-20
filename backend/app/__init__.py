"""VeriCraft application factory."""
import os
from flask import Flask, send_from_directory, jsonify
from app.config import get_config
from app.extensions import db, jwt, bcrypt, limiter, cors, migrate, talisman
from app.errors import register_error_handlers
from app.routes import (
    auth_bp, artisans_bp, verification_bp, contracts_bp, milestones_bp,
    escrow_bp, variations_bp, upload_bp, admin_bp, payment_bp,
)
from app.models import User, RevokedToken


def create_app(config_name=None):
    app = Flask(__name__, static_folder=None)
    app.config.from_object(get_config(config_name))

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Extensions
    db.init_app(app)
    jwt.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app, origins=app.config["CORS_ORIGINS"], supports_credentials=True)

    if app.config.get("USE_TALISMAN"):
        talisman.init_app(
            app,
            force_https=app.config.get("FORCE_HTTPS", False),
            force_https_permanent=app.config.get("FORCE_HTTPS", False),
            session_cookie_secure=True,
            content_security_policy=None,  # API-only; front-end served separately
            strict_transport_security=True,
            frame_options="DENY",
        )

    register_error_handlers(app)
    _register_jwt_handlers()

    # Dev/test convenience: create tables on a fresh DB so `flask run` works
    # out of the box without a manual `flask db upgrade`. Production stays on
    # migrations (ENV == "production" is skipped here).
    if app.config.get("ENV") != "production":
        with app.app_context():
            db.create_all()

    # Blueprints
    for bp in (
        auth_bp, artisans_bp, verification_bp, contracts_bp, milestones_bp,
        escrow_bp, variations_bp, upload_bp, admin_bp, payment_bp,
    ):
        app.register_blueprint(bp)

    @app.get("/api/health")
    @limiter.exempt  # keep-alive pingers (UptimeRobot, Render health check) must never be throttled
    def health():
        return jsonify({
            "status": "ok",
            "app": app.config["APP_NAME"],
            "version": app.config["APP_VERSION"],
            "env": app.config["ENV"],
        })

    # Optionally serve the built React SPA from /frontend/dist so the WHOLE app
    # (UI + API) runs from a single origin. This is the simplest, most robust
    # production setup: no CORS configuration and no SPA-rewrite rules needed
    # (the catch-all below returns index.html for any non-API path, so refreshes
    # on deep links like /client or /artisan/5 work).
    #   SERVE_FRONTEND=false -> never serve (default for a separate Supabase SPA)
    #   SERVE_FRONTEND=true  -> always serve, including production (single service)
    #   SERVE_FRONTEND=auto  -> serve only in non-production (default for local dev)
    _serve_frontend = (
        os.environ.get("SERVE_FRONTEND", "auto").lower()
    )
    _serve_spa = (
        _serve_frontend == "true"
        or (_serve_frontend == "auto" and app.config["ENV"] != "production")
    )
    # Project root is three levels up from this file (backend/app/__init__.py)
    _project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _dist = os.path.join(_project_root, "frontend", "dist")
    if _serve_frontend != "false" and _serve_spa and os.path.isdir(_dist):
        @app.route("/", defaults={"path": ""})
        @app.route("/<path:path>")
        def serve_frontend(path):
            full = os.path.join(_dist, path)
            if path and os.path.isfile(full):
                return send_from_directory(_dist, path)
            return send_from_directory(_dist, "index.html")

    return app


def _register_jwt_handlers():
    @jwt.unauthorized_loader
    def _unauthorized(reason):
        return jsonify(success=False, message="Authorization token is missing."), 401

    @jwt.invalid_token_loader
    def _invalid(reason):
        return jsonify(success=False, message="Invalid or expired token."), 401

    @jwt.expired_token_loader
    def _expired(jwt_header, jwt_payload):
        return jsonify(success=False, message="Session expired. Please log in again."), 401

    @jwt.revoked_token_loader
    def _revoked(jwt_header, jwt_payload):
        return jsonify(success=False, message="Token has been revoked."), 401

    @jwt.token_in_blocklist_loader
    def _check_blocklist(jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        if not jti:
            return False
        return RevokedToken.query.filter_by(jti=jti).first() is not None
