from __future__ import annotations

import html
import re
import socketserver
import threading
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
MAIL_DIR = REPO_ROOT / ".local-data" / "mailbox"
MAX_MESSAGE_BYTES = 1_000_000


def linkify(text: str) -> str:
    escaped = html.escape(text)
    return re.sub(
        r"https?://[^\s&lt;&gt;&quot;']+",
        lambda match: f'<a href="{match.group(0)}" rel="noreferrer">{match.group(0)}</a>',
        escaped,
    )


class SmtpHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        try:
            self.wfile.write(b"220 InvoiceTruth local mailbox ready\r\n")
            message: bytearray | None = None
            while True:
                line = self.rfile.readline(MAX_MESSAGE_BYTES + 2)
                if not line:
                    return
                command = line.decode("utf-8", errors="replace").strip()
                upper = command.upper()
                if message is not None:
                    if command == ".":
                        filename = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid4().hex}.eml"
                        (MAIL_DIR / filename).write_bytes(bytes(message))
                        message = None
                        self.wfile.write(b"250 Message stored in the local mailbox\r\n")
                    elif len(message) + len(line) > MAX_MESSAGE_BYTES:
                        message = None
                        self.wfile.write(b"552 Message exceeds local mailbox size limit\r\n")
                    else:
                        if line.startswith(b".."):
                            line = line[1:]
                        message.extend(line)
                    continue
                if upper.startswith(("EHLO ", "HELO ")):
                    self.wfile.write(b"250-localhost\r\n250-SIZE 1000000\r\n250 8BITMIME\r\n")
                elif upper.startswith(("MAIL FROM:", "RCPT TO:")) or upper in {"RSET", "NOOP"}:
                    self.wfile.write(b"250 OK\r\n")
                elif upper == "DATA":
                    message = bytearray()
                    self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                elif upper == "QUIT":
                    self.wfile.write(b"221 Bye\r\n")
                    return
                elif upper == "STARTTLS":
                    self.wfile.write(b"454 TLS is disabled for the loopback-only development mailbox\r\n")
                elif upper.startswith("AUTH "):
                    self.wfile.write(b"504 Authentication is not configured\r\n")
                else:
                    self.wfile.write(b"250 OK\r\n")
        except (BrokenPipeError, ConnectionResetError):
            return


class MailboxHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        messages = sorted(MAIL_DIR.glob("*.eml"), reverse=True)
        pieces = [
            "<!doctype html><html><head><meta charset='utf-8'>",
            "<meta name='viewport' content='width=device-width,initial-scale=1'>",
            "<title>InvoiceTruth local mailbox</title></head><body>",
            "<h1>InvoiceTruth local mailbox</h1>",
            "<p>Development only. Messages stay in the local workspace.</p>",
        ]
        for path in messages[:100]:
            parsed = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
            subject = html.escape(str(parsed.get("subject", "Email message")))
            body = parsed.get_body(preferencelist=("plain",)) if parsed.is_multipart() else parsed
            content = body.get_content() if body is not None else ""
            pieces.append(f"<section><h2>{subject}</h2><pre>{linkify(content)}</pre></section>")
        if not messages:
            pieces.append("<p>No messages received yet.</p>")
        pieces.append("</body></html>")
        payload = "\n".join(pieces).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    MAIL_DIR.mkdir(parents=True, exist_ok=True)
    smtp = socketserver.ThreadingTCPServer(("127.0.0.1", 1025), SmtpHandler)
    smtp.daemon_threads = True
    http = ThreadingHTTPServer(("127.0.0.1", 8025), MailboxHandler)
    threading.Thread(target=smtp.serve_forever, daemon=True).start()
    print("Local SMTP mailbox listening on 127.0.0.1:1025; browser: http://127.0.0.1:8025", flush=True)
    http.serve_forever()


if __name__ == "__main__":
    main()
