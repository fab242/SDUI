"""
core/sdui_client.py - Login + generische Requests gegen die Sdui-API.

Ein Client gehoert zu genau einem Account (eigener Token-Cache pro
Benutzer). Module (siehe app/modules/) bekommen eine fertig eingeloggte
Instanz und rufen darüber .get() mit dem jeweiligen Endpunkt-Pfad auf.
"""
from __future__ import annotations
import base64
import json
import logging
import time
from pathlib import Path
from typing import Any
import requests
log = logging.getLogger("sdui.client")
API_BASE = "https://api.sdui.app/v1"
USER_AGENT = "sdui-ha-bridge/2.0"
def _jwt_payload(token: str) -> dict:
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        return json.loads(base64.urlsafe_b64decode(part))
    except Exception:
        return {}
def _dig(obj: Any, *path, default=None):
    cur = obj
    for key in path:
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        else:
            return default
    return default if cur is None else cur
class SduiAuthError(RuntimeError):
    """Login fehlgeschlagen - falsche Zugangsdaten oder API-Format geändert."""
class SduiClient:
    def __init__(self, username: str, password: str, slink: str,
                 cache_file: Path) -> None:
        self.username = username
        self.password = password
        self.slink = slink
        self.cache_file = cache_file
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        self._token: str | None = None
        self._expires: float = 0.0
    def _load_cache(self) -> bool:
        try:
            data = json.loads(self.cache_file.read_text())
        except Exception:
            return False
        if data.get("expires", 0) - 120 > time.time():
            self._token, self._expires = data["token"], data["expires"]
            return True
        return False
    def _save_cache(self, token: str) -> None:
        payload = _jwt_payload(token)
        exp = float(payload.get("exp") or (time.time() + 3600))
        self._token, self._expires = token, exp
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps({"token": token, "expires": exp}))
            self.cache_file.chmod(0o600)
        except OSError as err:
            log.warning("Token-Cache nicht schreibbar (%s): %s", self.cache_file, err)
    def login(self) -> str:
        variants = [
            {"identifier": self.username, "password": self.password, "slink": self.slink},
            {"username": self.username, "password": self.password, "slink": self.slink},
            {"email": self.username, "password": self.password, "slink": self.slink},
        ]
        last_error = ""
        attempts: list[str] = []
        for body in variants:
            field_used = ",".join(sorted(k for k in body if k != "password" and k != "slink"))
            try:
                resp = self.session.post(f"{API_BASE}/auth/login", json=body, timeout=30)
            except requests.RequestException as err:
                last_error = str(err)
                attempts.append(f"[{field_used}] Verbindungsfehler: {err}")
                continue
            if resp.status_code == 200:
                data = resp.json()
                token = (_dig(data, "data", "access_token") or _dig(data, "data", "token")
                          or _dig(data, "access_token") or _dig(data, "token"))
                if token:
                    log.info("Login ok für %s (Feld-Variante: %s)", self.username, field_used)
                    self._save_cache(token)
                    return token
                last_error = f"HTTP 200 aber kein Token im Body (Keys: {list(data)})"
                attempts.append(f"[{field_used}] {last_error}")
            else:
                last_error = f"HTTP {resp.status_code}: {resp.text[:250]}"
                attempts.append(f"[{field_used}] {last_error}")
        log.info("Alle Login-Varianten für %s fehlgeschlagen:\n  %s",
                 self.username, "\n  ".join(attempts))
        raise SduiAuthError(
            f"Login für {self.username} fehlgeschlagen. Letzter Fehler: {last_error}"
        )
    def _token_valid(self) -> str:
        if self._token and self._expires - 120 > time.time():
            return self._token
        if self._load_cache():
            return self._token  # type: ignore[return-value]
        return self.login()
    def request(self, method: str, path: str, *, params: dict | None = None,
                json_body: dict | None = None, retry: bool = True) -> requests.Response:
        """Führt einen authentifizierten SDUI-Request aus.

        Neben den Lesezugriffen braucht die Bridge damit auch kleine,
        gezielte Schreibaktionen – derzeit ausschließlich das Markieren eines
        geöffneten Chats als gelesen.
        """
        headers = {"Authorization": f"Bearer {self._token_valid()}"}
        url = f"{API_BASE}/{path.lstrip('/')}"
        resp = self.session.request(method, url, headers=headers, params=params,
                                    json=json_body, timeout=30)
        if resp.status_code in (401, 403) and retry:
            log.info("Token für %s abgelaufen/ungültig, neuer Login", self.username)
            self._token = None
            self.cache_file.unlink(missing_ok=True)
            return self.request(method, path, params=params, json_body=json_body,
                                retry=False)
        return resp

    def get(self, path: str, params: dict | None = None, retry: bool = True) -> Any:
        resp = self.request("GET", path, params=params, retry=retry)
        resp.raise_for_status()
        return resp.json()

    def mark_chat_read(self, chat_id: str) -> bool:
        """Markiert einen geöffneten SDUI-Chat als gelesen.

        Die SDUI-API wird je nach Schul-Instanz mit leicht unterschiedlichen
        Routen betrieben. Es werden nur semantisch identische Endpunkte
        probiert; unbekannte Routen (404/405) bleiben ohne Seiteneffekt.
        """
        log.info("Markiere Chat %s in SDUI als gelesen", chat_id)
        candidates = (
            ("POST", f"channels/chats/{chat_id}/read"),
            ("PUT", f"channels/chats/{chat_id}/read"),
            ("POST", f"channels/chats/{chat_id}/messages/read"),
            ("PUT", f"channels/chats/{chat_id}/messages/read"),
        )
        for method, path in candidates:
            try:
                response = self.request(method, path, json_body={})
            except requests.RequestException as err:
                log.warning("Chat %s konnte nicht als gelesen markiert werden: %s",
                            chat_id, err)
                return False
            if response.status_code in (200, 201, 202, 204):
                log.info("Chat %s in SDUI als gelesen markiert (%s %s)",
                         chat_id, method, path)
                return True
            if response.status_code in (404, 405):
                log.info("SDUI-Lesestatus: %s %s -> HTTP %s (nächste Variante)",
                         method, path, response.status_code)
                continue
            log.warning("SDUI-Lesestatus für Chat %s abgelehnt: %s %s -> HTTP %s",
                        chat_id, method, path, response.status_code)
            return False
        log.warning("SDUI-Lesestatus für Chat %s nicht unterstützt (alle Routen 404/405)",
                    chat_id)
        return False
    def ensure_login(self) -> None:
        """Erzwingt einen gültigen Token, ohne von einem bestimmten
        Folge-Endpunkt abzuhängen. Wirft SduiAuthError bei Fehlschlag."""
        self._token_valid()
    @property
    def account_id(self) -> str | None:
        """Eigene Sdui-Account-ID aus dem JWT ('sub'-Claim). Nur nach
        erfolgtem Login verfügbar (ensure_login() vorher aufrufen)."""
        if not self._token:
            return None
        sub = _jwt_payload(self._token).get("sub")
        return str(sub) if sub is not None else None
    def me(self) -> Any:
        return self.get("users/me")
