"""Shared response helpers and small utilities."""
from flask import jsonify, request


def success_response(data=None, message=None, status=200, meta=None):
    body = {"success": True}
    if message is not None:
        body["message"] = message
    if data is not None:
        body["data"] = data
    if meta is not None:
        body["meta"] = meta
    return jsonify(body), status


def error_response(status, message, errors=None):
    body = {"success": False, "message": message}
    if errors is not None:
        body["errors"] = errors
    return jsonify(body), status


def paginate(query, schema, page=None, per_page=None):
    page = page or int(request.args.get("page", 1))
    per_page = min(per_page or int(request.args.get("per_page", 20)), 100)
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    # Accept either a Schema instance or class (marshmallow's dump is an
    # instance method and requires the object to serialize).
    if isinstance(schema, type):
        schema = schema()
    return {
        "items": schema.dump(paginated.items, many=True),
        "meta": {
            "page": paginated.page,
            "per_page": paginated.per_page,
            "total": paginated.total,
            "pages": paginated.pages,
        },
    }


def get_json_or_error(required_fields=None):
    data = request.get_json(silent=True)
    if data is None:
        return None, error_response(400, "Request body must be valid JSON.")
    if required_fields:
        missing = [f for f in required_fields if f not in data or data[f] in (None, "")]
        if missing:
            return None, error_response(
                400, "Missing required fields.", {"missing": missing}
            )
    return data, None
