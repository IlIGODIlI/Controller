import asyncio
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
import websockets

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
import server  # noqa: E402


class FakeKeyboard:
    def __init__(self):
        self.events = []

    def keyDown(self, key):
        self.events.append(("down", key))

    def keyUp(self, key):
        self.events.append(("up", key))


def run(scenario):
    """Start a real server on a free port and run the scenario against it."""

    async def go():
        remote = server.RemoteKeyboard(FakeKeyboard(), "secret")
        async with remote.serve("127.0.0.1", 0) as running:
            port = running.sockets[0].getsockname()[1]
            await asyncio.wait_for(scenario(remote.keyboard, f"127.0.0.1:{port}"), 10)

    asyncio.run(go())


async def settle(ws):
    """The reply to a ping proves every earlier message was handled."""
    await ws.send("ping")
    assert await ws.recv() == "pong"


async def until(condition):
    while not condition():
        await asyncio.sleep(0.01)


def test_press_and_release():
    async def scenario(keyboard, address):
        async with websockets.connect(f"ws://{address}/?token=secret") as ws:
            await ws.send("down:w")
            await ws.send("up:w")
            await settle(ws)
            assert keyboard.events == [("down", "w"), ("up", "w")]

    run(scenario)


@pytest.mark.parametrize("query", ["", "?token=", "?token=wrong", "?token=%C3%A9"])
def test_unpaired_clients_are_refused(query):
    async def scenario(keyboard, address):
        with pytest.raises(websockets.InvalidStatus) as error:
            await websockets.connect(f"ws://{address}/{query}")
        assert error.value.response.status_code == 401

    run(scenario)


def test_other_websites_are_refused_even_with_the_code():
    async def scenario(keyboard, address):
        with pytest.raises(websockets.InvalidStatus) as error:
            await websockets.connect(
                f"ws://{address}/?token=secret", origin="http://evil.example"
            )
        assert error.value.response.status_code == 403

    run(scenario)


def test_held_keys_are_released_when_the_phone_disappears():
    async def scenario(keyboard, address):
        ws = await websockets.connect(f"ws://{address}/?token=secret")
        await ws.send("down:shift")
        await settle(ws)
        ws.transport.abort()
        await until(lambda: ("up", "shift") in keyboard.events)

    run(scenario)


def test_key_stays_down_until_every_phone_lets_go():
    async def scenario(keyboard, address):
        url = f"ws://{address}/?token=secret"
        async with websockets.connect(url) as one, websockets.connect(url) as two:
            for ws in (one, two):
                await ws.send("down:a")
                await settle(ws)
            await one.send("up:a")
            await settle(one)
            assert keyboard.events == [("down", "a")]
            await two.send("up:a")
            await settle(two)
            assert keyboard.events == [("down", "a"), ("up", "a")]

    run(scenario)


@pytest.mark.parametrize(
    "message", ["down:win", "down:", "tap:a", "a", "up:a", b"\x00"]
)
def test_unexpected_messages_do_nothing(message):
    async def scenario(keyboard, address):
        async with websockets.connect(f"ws://{address}/?token=secret") as ws:
            await ws.send(message)
            await settle(ws)
            assert keyboard.events == []

    run(scenario)


def test_page_is_served_without_revealing_the_code():
    async def scenario(keyboard, address):
        def fetch(path):
            with urllib.request.urlopen(f"http://{address}{path}") as reply:
                return reply.read().decode()

        page = await asyncio.to_thread(fetch, "/")
        assert "<html" in page and "secret" not in page
        with pytest.raises(urllib.error.HTTPError):
            await asyncio.to_thread(fetch, "/../server.py")

    run(scenario)


def test_every_key_on_the_page_is_allowed():
    page = server.CLIENT_PAGE.read_text(encoding="utf-8")
    assert set(re.findall(r'data-key="([^"]+)"', page)) == server.ALLOWED_KEYS
