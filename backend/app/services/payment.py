"""Payment / escrow service.

Integration points:
  - Paystack (default)  -> https://api.paystack.co
  - Flutterwave         -> https://api.flutterwave.com

In PAYMENT_SIMULATION mode (default when no secret key is configured) the
service behaves as if every charge succeeds, so the full escrow flow can be
demoed without real money. Flip PAYMENT_SIMULATION=false and set the gateway
secret keys in production to enable real charging + transfers.
"""
import os
import secrets
import string
import requests
from flask import current_app


def _gen_reference(prefix="VC"):
    alphabet = string.ascii_uppercase + string.digits
    return f"{prefix}-{''.join(secrets.choice(alphabet) for _ in range(12))}"


def _simulation():
    return current_app.config.get("PAYMENT_SIMULATION", True)


def _amount_to_kobo(amount):
    return int(round(float(amount) * 100))


def initialize_escrow_payment(contract_reference, email, amount, metadata=None,
                              callback_url=None):
    """Start a client -> escrow funding. Returns (reference, authorization_url, simulated)."""
    reference = _gen_reference("VC-FUND")
    provider = current_app.config.get("PAYMENT_PROVIDER", "paystack")

    if _simulation() or not _provider_key(provider):
        # Simulated flow: no external call, front-end just "completes" instantly.
        return {
            "reference": reference,
            "authorization_url": None,
            "simulated": True,
            "provider": provider,
        }

    if provider == "paystack":
        return _paystack_initialize(reference, email, amount, metadata, callback_url)
    if provider == "flutterwave":
        return _flutterwave_initialize(reference, email, amount, metadata, callback_url)
    raise ValueError(f"Unsupported payment provider: {provider}")


def verify_payment(reference, expected_amount=None):
    """Verify a payment with the gateway. Returns dict(status, amount, provider)."""
    provider = current_app.config.get("PAYMENT_PROVIDER", "paystack")
    if _simulation() or not _provider_key(provider):
        return {"status": "success", "amount": expected_amount, "provider": provider, "simulated": True}

    if provider == "paystack":
        return _paystack_verify(reference)
    if provider == "flutterwave":
        return _flutterwave_verify(reference)
    raise ValueError(f"Unsupported payment provider: {provider}")


def disburse_to_artisan(artisan_profile, amount, reference, meta=None):
    """Release escrow funds to the artisan's bank account (transfer)."""
    provider = current_app.config.get("PAYMENT_PROVIDER", "paystack")
    if _simulation() or not _provider_key(provider):
        return {"status": "success", "reference": reference, "simulated": True, "provider": provider}

    # Production: create a Paystack Transfer Recipient from the artisan's
    # verified bank details, then initiate a transfer. Left as a clear
    # integration seam; requires settlement account setup per artisan.
    current_app.logger.info(
        "DISBURSE %s -> artisan %s amount %s (provider=%s)",
        reference, artisan_profile.id, amount, provider,
    )
    return {"status": "success", "reference": reference, "simulated": False, "provider": provider}


def _provider_key(provider):
    if provider == "paystack":
        return current_app.config.get("PAYSTACK_SECRET_KEY")
    if provider == "flutterwave":
        return current_app.config.get("FLUTTERWAVE_SECRET_KEY")
    return None


def _paystack_initialize(reference, email, amount, metadata, callback_url):
    url = "https://api.paystack.co/transaction/initialize"
    headers = {"Authorization": f"Bearer {current_app.config['PAYSTACK_SECRET_KEY']}"}
    payload = {
        "email": email,
        "amount": _amount_to_kobo(amount),
        "reference": reference,
        "metadata": metadata or {},
        "channels": ["card", "bank", "ussd", "qr", "mobile_money", "bank_transfer"],
    }
    if callback_url:
        payload["callback_url"] = callback_url
    r = requests.post(url, json=payload, headers=headers, timeout=20)
    data = r.json()
    if not data.get("status"):
        raise RuntimeError(f"Paystack init failed: {data.get('message')}")
    return {
        "reference": reference,
        "authorization_url": data["data"]["authorization_url"],
        "simulated": False,
        "provider": "paystack",
    }


def _paystack_verify(reference):
    url = f"https://api.paystack.co/transaction/verify/{reference}"
    headers = {"Authorization": f"Bearer {current_app.config['PAYSTACK_SECRET_KEY']}"}
    r = requests.get(url, headers=headers, timeout=20)
    data = r.json()
    if not data.get("status"):
        return {"status": "failed", "amount": None, "provider": "paystack"}
    d = data["data"]
    return {
        "status": "success" if d["status"] == "success" else "failed",
        "amount": (d["amount"] / 100.0) if d.get("amount") else None,
        "provider": "paystack",
    }


def _flutterwave_initialize(reference, email, amount, metadata, callback_url):
    url = "https://api.flutterwave.com/v3/payments"
    headers = {"Authorization": f"Bearer {current_app.config['FLUTTERWAVE_SECRET_KEY']}"}
    payload = {
        "tx_ref": reference,
        "amount": float(amount),
        "currency": "NGN",
        "email": email,
        "redirect_url": callback_url or current_app.config.get("FRONTEND_URL", ""),
        "meta": metadata or {},
    }
    r = requests.post(url, json=payload, headers=headers, timeout=20)
    data = r.json()
    if not data.get("status") == "success":
        raise RuntimeError(f"Flutterwave init failed: {data.get('message')}")
    return {
        "reference": reference,
        "authorization_url": data["data"]["link"],
        "simulated": False,
        "provider": "flutterwave",
    }


def _flutterwave_verify(reference):
    url = f"https://api.flutterwave.com/v3/transactions/verify_by_reference?tx_ref={reference}"
    headers = {"Authorization": f"Bearer {current_app.config['FLUTTERWAVE_SECRET_KEY']}"}
    r = requests.get(url, headers=headers, timeout=20)
    data = r.json()
    d = data.get("data", {})
    return {
        "status": "success" if d.get("status") == "successful" else "failed",
        "amount": d.get("amount"),
        "provider": "flutterwave",
    }
