import base64
import json
import os
from datetime import datetime, timezone

import psycopg
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def parse_expiry(value):
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def canonical_json(data):
    return json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("utf-8")


def utc_now():
    return datetime.now(timezone.utc)


def get_db_connection():
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL nao configurada.")
    return psycopg.connect(database_url)


def load_private_key():
    pem_b64 = os.environ.get("LICENSE_PRIVATE_KEY_PEM_B64", "").strip()
    pem_text = os.environ.get("LICENSE_PRIVATE_KEY_PEM", "").strip()

    if pem_b64:
        key_bytes = base64.b64decode(pem_b64)
    elif pem_text:
        key_bytes = pem_text.encode("utf-8")
    else:
        raise RuntimeError("LICENSE_PRIVATE_KEY_PEM_B64 ou LICENSE_PRIVATE_KEY_PEM nao configurada.")

    key = serialization.load_pem_private_key(key_bytes, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise RuntimeError("Chave privada invalida: esperado Ed25519.")
    return key


def fetch_license_record(license_key):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    license_key,
                    expires_at,
                    bound_hwid,
                    disabled,
                    platforms,
                    days_remaining,
                    activated_at,
                    first_app,
                    activation_count,
                    last_seen_at,
                    last_app
                FROM licenses
                WHERE license_key = %s
                """,
                (license_key,),
            )
            row = cur.fetchone()
            if row is None:
                return None

            return {
                "license_key": row[0],
                "expires_at": row[1].isoformat() if row[1] else "",
                "bound_hwid": row[2] or "",
                "disabled": bool(row[3]),
                "platforms": row[4] or [],
                "days_remaining": int(row[5] or 0),
                "activated_at": row[6].isoformat() if row[6] else "",
                "first_app": row[7] or "",
                "activation_count": int(row[8] or 0),
                "last_seen_at": row[9].isoformat() if row[9] else "",
                "last_app": row[10] or "",
            }


def bind_or_touch_license(license_key, hwid, app_name):
    now = utc_now()
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT bound_hwid, activation_count
                FROM licenses
                WHERE license_key = %s
                FOR UPDATE
                """,
                (license_key,),
            )
            row = cur.fetchone()
            if row is None:
                return

            bound_hwid = (row[0] or "").strip().upper()
            activation_count = int(row[1] or 0)

            if not bound_hwid:
                cur.execute(
                    """
                    UPDATE licenses
                    SET
                        bound_hwid = %s,
                        activated_at = %s,
                        first_app = %s,
                        activation_count = %s,
                        last_seen_at = %s,
                        last_app = %s
                    WHERE license_key = %s
                    """,
                    (hwid, now, app_name, activation_count + 1, now, app_name, license_key),
                )
            elif bound_hwid == hwid:
                cur.execute(
                    """
                    UPDATE licenses
                    SET
                        last_seen_at = %s,
                        last_app = %s
                    WHERE license_key = %s
                    """,
                    (now, app_name, license_key),
                )
        conn.commit()


def refresh_days_remaining(license_key, expires_at):
    expiry = parse_expiry(expires_at)
    if expiry is None:
        return 0

    days_remaining = max((expiry - utc_now()).days, 0)
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE licenses SET days_remaining = %s WHERE license_key = %s",
                (days_remaining, license_key),
            )
        conn.commit()
    return days_remaining


def build_signed_success(record, license_key, hwid, nonce, app_name, private_key):
    days_remaining = int(record.get("days_remaining", 0))
    expires_at = record.get("expires_at", "")
    platforms = record.get("platforms", [])
    signed_fields = {
        "app": app_name,
        "days_remaining": days_remaining,
        "expires_at": expires_at,
        "hwid": hwid,
        "issued_at": utc_now().isoformat(),
        "key": license_key,
        "nonce": nonce,
        "platforms": platforms,
    }
    signature = base64.b64encode(private_key.sign(canonical_json(signed_fields))).decode("ascii")
    return {
        "success": True,
        "message": "Licenca valida.",
        "days_remaining": days_remaining,
        "expires_at": expires_at,
        "config": {"platforms": platforms},
        "proof": {
            "alg": "Ed25519",
            "signature": signature,
            "signed_fields": signed_fields,
        },
    }


def build_legacy_success(record):
    return {
        "success": True,
        "message": "Licenca valida.",
        "days_remaining": int(record.get("days_remaining", 0)),
        "expires_at": record.get("expires_at", ""),
        "config": {"platforms": record.get("platforms", [])},
    }
