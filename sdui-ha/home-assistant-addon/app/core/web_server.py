"""
core/web_server.py - Kleiner HTTP-Server im Container, der auf Klicks aus
Home Assistant reagiert: ruft live Sdui-Nachrichten für einen Chat ab und
zeigt sie als einfache HTML-Seite an. Läuft nur im Dauerbetrieb (nicht bei
--once/--account/--module), in einem Hintergrund-Thread neben der
Polling-Schleife.

Route: GET /chat/<account-slug>/<chat-id>

Sicherheitshinweis: dieser Endpunkt hat keine eigene Authentifizierung -
er ist fürs lokale Heimnetz gedacht. Nicht ohne weiteren Schutz (z.B.
Reverse-Proxy mit Login) ins Internet weiterleiten.
"""
from __future__ import annotations
import html
import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from app.config import Account
from app.core.sdui_client import SduiAuthError, SduiClient
from app.core.util import dig, entity_name, to_dt
log = logging.getLogger("sdui.web")
PATH_RE = re.compile(r"^/chat/([a-z0-9_]+)/(\d+)/?$")
PAGE_CSS = """
body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; background:#e9edf1;
       margin:0; padding:24px; color:#2c2f36; }
.card { max-width:520px; margin:0 auto; background:#e9edf1; border-radius:24px;
        box-shadow: 8px 8px 16px #c6cbd1, -8px -8px 16px #ffffff; padding:20px; }
h1 { font-size:1.2em; margin:0 0 16px 0; }
.msg { background:#f2f4f7; border-radius:12px; padding:10px 14px; margin-bottom:10px; }
.msg .meta { font-size:0.75em; color:#8a8f98; margin-bottom:4px; }
.msg .text { white-space: pre-wrap; }
.msg .image { display:block; width:100%; max-height:420px; object-fit:contain;
              border-radius:8px; margin-top:8px; background:#e3e7eb; }
.msg .attachment { display:inline-block; margin-top:8px; color:#2563a6; }
.empty, .error { font-style: italic; }
.error { color:#b3261e; }
html, body { scrollbar-width: none; -ms-overflow-style: none; }
html::-webkit-scrollbar, body::-webkit-scrollbar { display: none; width: 0; height: 0; }
body { background: transparent; margin: 0; padding: 0; }
.card { max-width: none; margin: 0; background: transparent; border-radius: 0;
        box-shadow: none; padding: 0; }

.msg {
  background: #ffffff;
  border-radius: 18px;
  padding: 12px 14px;
  margin: 12px 4px;
  box-shadow: -5px -5px 10px #ffffff, 5px 5px 10px #c6cbd1;
}
.msg .meta { color: #7b8798; margin-bottom: 6px; }
.msg .text { color: #2d3748; line-height: 1.4; }
.msg .image {
  border-radius: 14px;
  box-shadow: -3px -3px 7px #ffffff, 3px 3px 7px #c6cbd1;
}

.msg {
  background: #e9edf1 !important;
  border-radius: 18px !important;
  margin: 16px 8px !important;
  padding: 14px 16px !important;
  box-shadow: -9px -9px 18px #ffffff, 9px 9px 18px #b8c0c9 !important;
}

.msg {
  background: #ffffff !important;
  border: 1px solid #edf1f5 !important;
  border-radius: 18px !important;
  margin: 16px 8px !important;
  padding: 14px 16px !important;
  box-shadow: -5px -5px 12px #ffffff, 7px 7px 14px #c7cfd8 !important;
}

body {
  padding: 20px !important;
  box-sizing: border-box !important;
}
.card {
  overflow: visible !important;
}
.msg {
  background: #ffffff !important;
  border: 1px solid #edf1f5 !important;
  border-radius: 18px !important;
  margin: 14px 6px 26px !important;
  padding: 14px 16px !important;
  box-shadow: -10px -10px 20px #ffffff, 10px 10px 20px #b7c0c9 !important;
}

"""
def find_messages(payload) -> list[dict]:
    root = payload.get("data", payload) if isinstance(payload, dict) else payload
    for key in ("messages", "items", "data"):
        node = dig(root, key)
        if isinstance(node, dict):
            values = [v for v in node.values() if isinstance(v, dict)]
            if values:
                return values
        if isinstance(node, list) and node and isinstance(node[0], dict):
            return node
    if isinstance(root, list):
        return [x for x in root if isinstance(x, dict)]
    if isinstance(root, dict):
        values = [v for v in root.values() if isinstance(v, dict)]
        if values:
            return values
    return []
SYSTEM_EVENTS = {"knocks.requested", "news.posted", "knocks.accepted", "knocks.declined"}
def normalize_message(raw: dict) -> dict:
    sender = (entity_name(raw.get("user")) or entity_name(raw.get("author"))
              or entity_name(raw.get("sender")) or entity_name(raw.get("from"))
              or "Unbekannt")
    text = ""
    for key in ("text", "body", "content", "message"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            text = value.strip()
            break
    when = to_dt(raw.get("created_at") or raw.get("sent_at") or raw.get("timestamp"))
    file_info = raw.get("file") if isinstance(raw.get("file"), dict) else {}
    file_meta = file_info.get("meta") if isinstance(file_info.get("meta"), dict) else {}
    mime_type = str(file_info.get("type") or "").lower()
    image_url = ""
    image_link = ""
    if mime_type.startswith("image/") or file_meta.get("has_image"):
        # Sdui liefert signierte, zeitlich begrenzte Bild-URLs. Die
        # mittelgroße Variante bleibt länger gültig und passt ins Popup.
        image_url = str(file_meta.get("medium_uri") or file_meta.get("uri") or "")
        image_link = str(file_meta.get("uri") or image_url)
    attachment_url = str(file_meta.get("download_uri") or file_meta.get("uri") or "")
    attachment_name = str(file_info.get("name") or raw.get("content") or "Anhang")
    return {
        "sender": sender,
        "text": text or "(kein Text erkannt)",
        "zeit": when.strftime("%d.%m. %H:%M") if when else "",
        "_sort": when.isoformat() if when else "",
        "_system": text.strip() in SYSTEM_EVENTS,
        "image_url": image_url,
        "image_link": image_link,
        "attachment_url": attachment_url if file_info and not image_url else "",
        "attachment_name": attachment_name,
    }
def render_page(chat_id: str, messages: list[dict], error: str | None = None) -> bytes:
    body = []
    if error:
        body.append(f'<p class="error">{html.escape(error)}</p>')
    elif not messages:
        body.append('<p class="empty">Keine Nachrichten gefunden.</p>')
    else:
        for m in messages:
            image_html = ""
            if m["image_url"]:
                image_html = (
                    f'<a href="{html.escape(m["image_link"], quote=True)}" target="_blank" rel="noopener">'
                    f'<img class="image" src="{html.escape(m["image_url"], quote=True)}" '
                    f'alt="{html.escape(m["attachment_name"], quote=True)}"></a>'
                )
            attachment_html = ""
            if m["attachment_url"]:
                attachment_html = (
                    f'<a class="attachment" href="{html.escape(m["attachment_url"], quote=True)}" '
                    f'target="_blank" rel="noopener">📎 {html.escape(m["attachment_name"])}</a>'
                )
            body.append(
                f'<div class="msg"><div class="meta">{html.escape(m["sender"])}'
                f' · {html.escape(m["zeit"])}</div>'
                f'<div class="text">{html.escape(m["text"])}</div>{image_html}{attachment_html}</div>'
            )
    doc = (
        "<!DOCTYPE html><html lang=\"de\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>Sdui Chat</title><style>{PAGE_CSS}</style></head>"
        f"<body><div class=\"card\">{''.join(body)}</div></body></html>"
    )
    return doc.encode("utf-8")
def make_handler(clients: dict[str, tuple[Account, SduiClient]]):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            log.debug("%s - %s", self.address_string(), fmt % args)
        def do_GET(self) -> None:
            path = urlparse(self.path).path
            match = PATH_RE.match(path)
            if not match:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"Not found")
                return
            slug, chat_id = match.groups()
            entry = clients.get(slug)
            if not entry:
                self._respond(render_page(chat_id, [], f"Unbekannter Account: {slug}"))
                return
            account, client = entry
            try:
                payload = client.get(f"channels/chats/{chat_id}/messages", {"page": 1})
                if os.getenv("SDUI_DEBUG_DUMP"):
                    dump_dir = client.cache_file.parent / "dump"
                    dump_dir.mkdir(parents=True, exist_ok=True)
                    dump_file = dump_dir / f"chat_{slug}_{chat_id}.json"
                    dump_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
                    log.info("Chat-Rohdaten geschrieben: %s", dump_file)
                messages = [normalize_message(m) for m in find_messages(payload)]
                messages = [m for m in messages if not m["_system"]]
                messages.sort(key=lambda m: m["_sort"], reverse=True)
                # Ein bewusstes Öffnen im HA-Dashboard entspricht dem Öffnen
                # des Chats in SDUI: erst erfolgreich laden, dann den
                # Lesestatus an SDUI zurückschreiben.
                client.mark_chat_read(chat_id)
                log.info("Chat %s (%s) abgerufen: %d Nachrichten",
                         chat_id, account.name, len(messages))
                self._respond(render_page(chat_id, messages))
            except SduiAuthError as err:
                self._respond(render_page(chat_id, [], f"Login fehlgeschlagen: {err}"))
            except Exception as err:
                log.exception("Fehler beim Abrufen von Chat %s", chat_id)
                self._respond(render_page(chat_id, [], f"Fehler: {err}"))
        def _respond(self, body: bytes) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return Handler
def start_server(clients: dict[str, tuple[Account, SduiClient]], port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("0.0.0.0", port), make_handler(clients))
    log.info("Webserver gestartet auf Port %d", port)
    return server
