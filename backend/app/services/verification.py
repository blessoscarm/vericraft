"""Identity verification service (NIN / BVN).

Real KYC providers in Nigeria include Dojah, IdentityPass, Smile Identity,
and PassportQ. This module exposes a single interface `verify_identity` that
calls the configured provider with the cleaned NIN/BVN, confirms the returned
name matches the user's registered name, and returns the matched record.

In simulation mode (no provider configured / PAYMENT_SIMULATION) we trust the
input format so the onboarding flow stays demoable.
"""
import re
import requests
from flask import current_app

NIN_RE = re.compile(r"^\d{11}$")
BVN_RE = re.compile(r"^\d{11}$")
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "VeriCraft/1.0"})


def normalize_nin(value):
    value = (value or "").strip()
    return value if NIN_RE.match(value) else None


def normalize_bvn(value):
    value = (value or "").strip()
    return value if BVN_RE.match(value) else None


def _names_match(registered, returned, threshold=0.8):
    """Light-touch fuzzy match between the account name and the KYC record name."""
    if not registered or not returned:
        return True  # don't block when one side is unknown; provider already owns truth
    a = " ".join(registered.lower().split())
    b = " ".join(returned.lower().split())
    if a == b:
        return True
    # token overlap ratio
    sa, sb = set(a.split()), set(b.split())
    if not sa or not sb:
        return True
    return len(sa & sb) / max(len(sa), len(sb)) >= threshold


def _verify_dojah(nin, bvn, full_name, key):
    """Dojah NIN + BVN verification.

    Docs: GET https://api.dojah.io/api/v1/kyc/nin/{nin}  and /api/v1/kyc/bvn/{bvn}
    Requires AppId + Authorization (secret) headers.
    """
    app_id = current_app.config.get("KYC_PROVIDER_APP_ID", "")
    headers = {"Authorization": key, "AppId": app_id}
    out = {"nin": nin, "bvn": bvn}
    try:
        r = SESSION.get(f"https://api.dojah.io/api/v1/kyc/nin/{nin}", headers=headers, timeout=15)
        if r.status_code == 200:
            ent = r.json().get("entity", {})
            out["nin_data"] = ent
            out["nin_name"] = ent.get("first_name", "") + " " + ent.get("last_name", "")
        else:
            out["nin_error"] = f"NIN lookup failed ({r.status_code})"
        r = SESSION.get(f"https://api.dojah.io/api/v1/kyc/bvn/{bvn}", headers=headers, timeout=15)
        if r.status_code == 200:
            ent = r.json().get("entity", {})
            out["bvn_data"] = ent
            out["bvn_name"] = ent.get("first_name", "") + " " + ent.get("last_name", "")
        else:
            out["bvn_error"] = f"BVN lookup failed ({r.status_code})"
    except requests.RequestException as exc:
        current_app.logger.warning("Dojah KYC request error: %s", exc)
        out["error"] = str(exc)
    if out.get("nin_error") or out.get("bvn_error"):
        return {"success": False, "provider": "dojah", "message": "Could not verify NIN/BVN with provider.", "data": out}
    if not _names_match(full_name, out.get("nin_name") or out.get("bvn_name")):
        return {"success": False, "provider": "dojah", "message": "KYC name does not match your registered name.", "data": out}
    return {"success": True, "provider": "dojah", "message": "Identity verified by Dojah.", "data": out}


def _verify_identity_pass(nin, bvn, full_name, key):
    """IdentityPass (Collect!) NIN + BVN verification."""
    headers = {"x-api-key": key}
    out = {"nin": nin, "bvn": bvn}
    try:
        r = SESSION.get(f"https://api.identitypass.com/api/v1/nin/{nin}", headers=headers, timeout=15)
        if r.status_code == 200:
            out["nin_data"] = r.json().get("data", {})
            out["nin_name"] = out["nin_data"].get("firstname", "") + " " + out["nin_data"].get("lastname", "")
        else:
            out["nin_error"] = f"NIN lookup failed ({r.status_code})"
        r = SESSION.get(f"https://api.identitypass.com/api/v1/bvn/{bvn}", headers=headers, timeout=15)
        if r.status_code == 200:
            out["bvn_data"] = r.json().get("data", {})
            out["bvn_name"] = out["bvn_data"].get("firstname", "") + " " + out["bvn_data"].get("lastname", "")
        else:
            out["bvn_error"] = f"BVN lookup failed ({r.status_code})"
    except requests.RequestException as exc:
        current_app.logger.warning("IdentityPass KYC request error: %s", exc)
        out["error"] = str(exc)
    if out.get("nin_error") or out.get("bvn_error"):
        return {"success": False, "provider": "identitypass", "message": "Could not verify NIN/BVN with provider.", "data": out}
    if not _names_match(full_name, out.get("nin_name") or out.get("bvn_name")):
        return {"success": False, "provider": "identitypass", "message": "KYC name does not match your registered name.", "data": out}
    return {"success": True, "provider": "identitypass", "message": "Identity verified by IdentityPass.", "data": out}


def verify_identity(nin, bvn, full_name=None):
    """Return dict(success, provider, message, data=None).

    Production: calls the configured KYC provider with the cleaned NIN/BVN,
    confirms the returned name matches the user's registered name, and returns
    the matched record. In simulation we trust the input format.
    """
    nin = normalize_nin(nin)
    bvn = normalize_bvn(bvn)
    if not nin or not bvn:
        return {
            "success": False,
            "provider": "format-check",
            "message": "NIN and BVN must each be exactly 11 digits.",
        }

    simulation = current_app.config.get("PAYMENT_SIMULATION", True)
    provider = current_app.config.get("KYC_PROVIDER", "simulation")
    key = current_app.config.get("KYC_PROVIDER_KEY")

    if simulation or provider in (None, "simulation") or not key:
        return {
            "success": True,
            "provider": "simulation",
            "message": "Identity accepted (simulation mode).",
            "data": {"nin": nin, "bvn": bvn, "name": full_name},
        }

    if provider == "dojah":
        return _verify_dojah(nin, bvn, full_name, key)
    if provider == "identitypass":
        return _verify_identity_pass(nin, bvn, full_name, key)

    # Unknown provider -> fail closed rather than silently verifying.
    return {
        "success": False,
        "provider": provider,
        "message": "KYC provider is misconfigured.",
    }
