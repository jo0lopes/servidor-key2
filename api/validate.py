import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler

from lib.license_core import (
    bind_or_touch_license,
    build_legacy_success,
    build_signed_success,
    fetch_license_record,
    load_private_key,
    parse_expiry,
    refresh_days_remaining,
)


class handler(BaseHTTPRequestHandler):
    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            self._send_json({"error": "invalid_request", "message": "JSON invalido."}, status=400)
            return

        try:
            private_key = load_private_key()
        except Exception as exc:
            self._send_json({"error": "server_misconfigured", "message": str(exc)}, status=500)
            return

        license_key = str(payload.get("key") or payload.get("p_key") or "").strip().upper()
        hwid = str(payload.get("hwid") or payload.get("p_hwid") or "").strip().upper()
        nonce = str(payload.get("nonce") or "").strip()
        app_name = str(payload.get("app") or "").strip() or "ApiMaster"

        if not hwid:
            self._send_json({"error": "invalid_request", "message": "HWID obrigatorio."}, status=200)
            return

        record = fetch_license_record(license_key)
        if not license_key or not record:
            self._send_json({"error": "invalid_key", "message": "Chave invalida."}, status=200)
            return

        if record.get("disabled"):
            self._send_json({"error": "invalid_key", "message": "Chave desativada."}, status=200)
            return

        expires_at = record.get("expires_at", "")
        expiry = parse_expiry(expires_at)
        if expiry and expiry < datetime.now(timezone.utc):
            self._send_json(
                {"error": "expired", "message": "Licenca expirada.", "expired_at": expires_at},
                status=200,
            )
            return

        bound_hwid = str(record.get("bound_hwid") or "").strip().upper()
        if bound_hwid and bound_hwid != hwid:
            self._send_json(
                {"error": "hwid_mismatch", "message": "Licenca vinculada a outro computador."},
                status=200,
            )
            return

        bind_or_touch_license(license_key, hwid, app_name)
        if expiry:
            record["days_remaining"] = refresh_days_remaining(license_key, expires_at)
        else:
            record["days_remaining"] = int(record.get("days_remaining", 0))

        record["bound_hwid"] = hwid

        if not nonce:
            self._send_json(build_legacy_success(record), status=200)
            return

        self._send_json(build_signed_success(record, license_key, hwid, nonce, app_name, private_key), status=200)

    def do_GET(self):
        self._send_json({"error": "method_not_allowed"}, status=405)

    def log_message(self, format, *args):
        return
