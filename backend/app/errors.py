"""Centralized JSON error handlers (no HTML error pages leaked to API)."""
from flask import jsonify, request
from werkzeug.exceptions import HTTPException
from marshmallow import ValidationError


def register_error_handlers(app):
    @app.errorhandler(ValidationError)
    def handle_validation(e):
        return jsonify(success=False, message="Validation error.", errors=e.messages), 400

    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(405)
    def handle_http(e):
        description = e.description if isinstance(e, HTTPException) else "Error"
        return jsonify(success=False, message=description), e.code or 400

    @app.errorhandler(413)
    def handle_too_large(e):
        return (
            jsonify(success=False, message="Uploaded file is too large."),
            413,
        )

    @app.errorhandler(429)
    def handle_ratelimit(e):
        return (
            jsonify(
                success=False,
                message="Too many requests. Please slow down and try again shortly.",
            ),
            429,
        )

    @app.errorhandler(500)
    def handle_server_error(e):
        app.logger.exception("Unhandled server error")
        return (
            jsonify(success=False, message="An unexpected error occurred."),
            500,
        )
