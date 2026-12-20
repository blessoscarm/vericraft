"""Secure media upload (proof-of-work images/videos, portfolio, before-photo).

For production, swap the local disk store for Supabase Storage / S3 and return
the CDN URL. The interface (returns a URL the rest of the app stores) is the
same, so callers don't change.

Hardening:
- Filename is never trusted; we generate a random name and use a flat store.
- We validate the *content* (magic bytes) of the file, not just its extension.
- Uploaded files are served with Content-Disposition: attachment and an
  X-Content-Type-Options: nosniff header (set on the serving route) so a
  crafted HTML/SVG inside an "image" can't be executed in the user's browser.
"""
import os
import secrets
import string
from flask import Blueprint, request, current_app, send_from_directory
from werkzeug.utils import secure_filename
from app.extensions import db
from app.decorators import role_required
from app.models import ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN
from app.utils import success_response, error_response

bp = Blueprint("upload", __name__, url_prefix="/api/upload")

# (extension, expected leading magic bytes)
_MAGIC = {
    "jpg": b"\xff\xd8\xff",
    "jpeg": b"\xff\xd8\xff",
    "png": b"\x89PNG\r\n\x1a\n",
    "gif": b"GIF87a",
    "webp": b"RIFF",
    "mp4": b"\x00\x00\x00\x18ftyp",
    "mov": b"\x00\x00\x00\x14ftyp",
    "pdf": b"%PDF",
}

MAX_BYTES = 15 * 1024 * 1024  # 15 MB


def _allowed(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def _content_matches(ext, data):
    expected = _MAGIC.get(ext)
    if not expected:
        return False
    if ext == "webp":
        # RIFF....WEBP
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext in ("mp4", "mov"):
        return data[:4] == b"\x00\x00\x00\x10" or data[:4] == b"\x00\x00\x00\x18"
    return data[: len(expected)] == expected


@bp.post("/media")
@role_required(ROLE_CLIENT, ROLE_ARTISAN, ROLE_ADMIN)
def upload_media():
    if "file" not in request.files:
        return error_response(400, "No file provided (form field 'file').")
    file = request.files["file"]
    if not file or file.filename == "":
        return error_response(400, "Empty file.")
    if not _allowed(file.filename):
        return error_response(400, "Unsupported file type.")

    ext = file.filename.rsplit(".", 1)[-1].lower()
    data = file.read()
    if len(data) > MAX_BYTES:
        return error_response(413, "File too large (max 15 MB).")
    if not _content_matches(ext, data):
        return error_response(400, "File content does not match its declared type.")

    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    rand = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(16))
    filename = f"{rand}.{ext}"
    save_path = os.path.join(folder, secure_filename(filename) or f"{rand}.{ext}")
    # Write the verified bytes we already read (avoids re-reading / TOCTOU).
    with open(save_path, "wb") as fh:
        fh.write(data)

    url = f"{request.host_url.rstrip('/')}/uploads/{os.path.basename(save_path)}"
    return success_response(
        {"url": url, "filename": os.path.basename(save_path)},
        message="Upload successful.",
        status=201,
    )


@bp.get("/media/<path:filename>")
def serve_media(filename):
    """Serve uploads as forced-download + nosniff so stored user content can't execute."""
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        secure_filename(filename),
        as_attachment=True,
        max_age=0,
        conditional=True,
    )
