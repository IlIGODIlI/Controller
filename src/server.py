"""ROV: turns a phone's browser into a keyboard for this PC.

One port serves both the controller page (HTTP) and the key events (WebSocket).
Each run creates a pairing code. Only a client that knows it can press keys.
"""

import argparse
import asyncio
import logging
import secrets
import socket
import string
import sys
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import websockets
from websockets.datastructures import Headers
from websockets.http11 import Response

logger = logging.getLogger("ROVServer")

CLIENT_PAGE = Path(__file__).parent / "client" / "index.html"

# Only the keys the controller page offers. Without this list, a client could
# press anything the operating system understands, including shortcut keys.
ALLOWED_KEYS = frozenset(string.ascii_lowercase + string.digits) | {
    "shift",
    "backspace",
    "left",
    "down",
    "up",
    "right",
    "space",
    "enter",
}


def system_keyboard():
    """Imported on use, because pyautogui needs a display and tests don't have one."""
    import pyautogui

    pyautogui.PAUSE = 0
    pyautogui.FAILSAFE = False
    return pyautogui


def get_local_ip():
    """Find this PC's address on the local network. No packet is actually sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def respond(status, body, content_type="text/plain"):
    return Response(
        status.value,
        status.phrase,
        Headers(
            [
                ("Content-Type", f"{content_type}; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Referrer-Policy", "no-referrer"),  # the page address holds the code
                ("Cache-Control", "no-store"),
                ("Connection", "close"),
            ]
        ),
        body,
    )


class RemoteKeyboard:
    def __init__(self, keyboard, token):
        self.keyboard = keyboard
        self.token = token
        self.holders = {}  # key -> clients currently holding it

    # -- access ---------------------------------------------------------------

    def is_paired(self, path):
        given = parse_qs(urlsplit(path).query).get("token", [""])[0]
        return secrets.compare_digest(given.encode(), self.token.encode())

    async def process_request(self, _connection, request):
        """Runs before any WebSocket is accepted. Returning None allows the upgrade."""
        if "upgrade" in request.headers:
            origin = request.headers.get("Origin")
            if origin and urlsplit(origin).netloc != request.headers.get("Host"):
                return respond(HTTPStatus.FORBIDDEN, b"Wrong origin")
            if not self.is_paired(request.path):
                return respond(HTTPStatus.UNAUTHORIZED, b"Not paired")
            return None

        if urlsplit(request.path).path in ("/", "/index.html"):
            return respond(HTTPStatus.OK, CLIENT_PAGE.read_bytes(), "text/html")
        return respond(HTTPStatus.NOT_FOUND, b"Not found")

    # -- keys -------------------------------------------------------------------

    def press(self, client, key):
        holders = self.holders.setdefault(key, set())
        if not holders:
            self.keyboard.keyDown(key)
        holders.add(client)

    def release(self, client, key):
        holders = self.holders.get(key, set())
        if client in holders:
            holders.remove(client)
            if not holders:
                self.keyboard.keyUp(key)

    def release_all(self, client):
        for key in list(self.holders):
            self.release(client, key)

    async def handle(self, websocket):
        logger.info("Phone connected from %s", websocket.remote_address[0])
        try:
            async for message in websocket:
                if message == "ping":
                    await websocket.send("pong")
                    continue
                command, _, key = str(message).partition(":")
                if key not in ALLOWED_KEYS or command not in ("down", "up"):
                    logger.warning("Ignored an unknown message")
                elif command == "down":
                    self.press(websocket, key)
                else:
                    self.release(websocket, key)
        except websockets.ConnectionClosedError:
            pass  # phones drop off Wi-Fi all the time
        finally:
            # A phone that disappears mid-press must not leave a key held down
            self.release_all(websocket)
            logger.info("Phone disconnected")

    def serve(self, host, port):
        return websockets.serve(
            self.handle,
            host,
            port,
            ping_interval=5,
            ping_timeout=5,
            max_size=64,  # the longest valid message is 14 characters
            process_request=self.process_request,
        )


def show_qr(url):
    try:
        import qrcode

        qrcode.make(url).show()
    except Exception as error:  # a missing image viewer shouldn't stop the server
        logger.warning("Could not show the QR code: %s", error)


async def main():
    parser = argparse.ArgumentParser(description="Use a phone as a keyboard")
    parser.add_argument("--host", default="0.0.0.0", help="address to listen on")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-qr", action="store_true", help="don't open a QR code")
    args = parser.parse_args()

    remote = RemoteKeyboard(system_keyboard(), secrets.token_urlsafe(12))
    async with remote.serve(args.host, args.port):
        address = get_local_ip() if args.host == "0.0.0.0" else args.host
        url = f"http://{address}:{args.port}/?token={remote.token}"
        print(f"\nOpen this on your phone, or scan the QR code:\n\n  {url}\n")
        print("Anyone with this address can type on this PC until you stop the server.")
        if not args.no_qr:
            show_qr(url)
        await asyncio.Future()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Stopped.")
