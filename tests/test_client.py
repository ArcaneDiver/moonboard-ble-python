"""Behaviour of the client against a simulated controller.

The failures simulated here were all seen on a real one.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from itertools import pairwise
from types import SimpleNamespace
from typing import Any

import pytest
from bleak.exc import BleakDeviceNotFoundError, BleakError

import moonboard_ble._client as client_module
from moonboard_ble import (
    BoardConnectionError,
    BoardNotFoundError,
    Grid,
    Hold,
    MoonBoard,
    Pacing,
    ProtocolError,
    UnsupportedControllerError,
    discover,
)

NORDIC = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
REDBEARLAB = "713d0003-503e-4c75-ba94-3148f18d941e"
PRO_SERVICE = "7a112233-4455-6677-8899-aabbccddee01"
FAST = Pacing(chunks_per_second=1e6, oversize_interval=0)
ELEVEN_HOLDS = [Hold.move(f"{column}9") for column in "ABCDEFGHIJK"]


class Services:
    def __init__(self, characteristics: dict[str, list[str]], services: set[str]):
        self.characteristics = characteristics
        self.services = services

    def get_characteristic(self, uuid: str) -> Any:
        if uuid not in self.characteristics:
            return None
        return SimpleNamespace(uuid=uuid, properties=self.characteristics[uuid])

    def get_service(self, uuid: str) -> Any:
        return object() if uuid in self.services else None


class Radio:
    """Stands in for bleak, and records what reaches the controller."""

    def __init__(self) -> None:
        self.nearby: list[tuple[Any, Any]] = [advert("MoonBoard A")]
        self.characteristics = {NORDIC: ["write", "write-without-response"]}
        self.services: set[str] = set()
        self.connect_error: Exception | None = None
        self.write_error: Exception | None = None
        self.write_hangs = False
        self.disconnect_hangs = False
        self.disconnect_delay = 0.0
        self.write_gate: asyncio.Event | None = None
        self.writes: list[tuple[str, bytes, bool]] = []
        self.write_times: list[float] = []
        self.clients: list[FakeClient] = []

    @property
    def received(self) -> bytes:
        return b"".join(data for _, data, _ in self.writes)


class FakeClient:
    def __init__(
        self,
        radio: Radio,
        device: Any,
        disconnected_callback: Callable[[Any], None],
        timeout: float,
    ):
        self.radio, self.device, self.timeout = radio, device, timeout
        self.callback = disconnected_callback
        self.is_connected = False
        self.disconnects = 0
        self.services = Services(radio.characteristics, radio.services)
        radio.clients.append(self)

    async def connect(self) -> None:
        if self.radio.connect_error:
            raise self.radio.connect_error
        self.is_connected = True

    async def disconnect(self) -> None:
        self.disconnects += 1
        if self.radio.disconnect_hangs:
            await asyncio.sleep(3600)
        await asyncio.sleep(self.radio.disconnect_delay)
        self.drop()

    def drop(self) -> None:
        self.is_connected = False
        self.callback(self)

    async def write_gatt_char(self, char: Any, data: bytes, response: bool) -> None:
        if self.radio.write_hangs:
            await asyncio.sleep(3600)
        if self.radio.write_error:
            raise self.radio.write_error
        if self.radio.write_gate:
            await self.radio.write_gate.wait()
        await asyncio.sleep(0)  # let other tasks run, as a real write does
        self.radio.writes.append((char.uuid, bytes(data), response))
        self.radio.write_times.append(asyncio.get_running_loop().time())


def advert(name: str | None, local_name: str | None = None) -> tuple[Any, Any]:
    return SimpleNamespace(name=name), SimpleNamespace(local_name=local_name)


@pytest.fixture
def radio(monkeypatch: pytest.MonkeyPatch) -> Radio:
    radio = Radio()

    class FakeScanner:
        @staticmethod
        async def find_device_by_filter(
            matches: Callable[[Any, Any], bool], timeout: float
        ) -> Any:
            return next((d for d, a in radio.nearby if matches(d, a)), None)

        @staticmethod
        async def discover(timeout: float, return_adv: bool) -> Any:
            assert return_adv
            return {str(i): pair for i, pair in enumerate(radio.nearby)}

    def fake_client(device: Any, **kwargs: Any) -> FakeClient:
        return FakeClient(radio, device, **kwargs)

    monkeypatch.setattr(client_module, "BleakScanner", FakeScanner)
    monkeypatch.setattr(client_module, "BleakClient", fake_client)
    return radio


# Finding a controller


@pytest.mark.parametrize(
    "name", ["MoonBoard A", "Moonboard A", "MOONBOARD", "moonboard b"]
)
async def test_finds_the_board_whatever_the_case_of_its_name(
    radio: Radio, name: str
) -> None:
    radio.nearby = [advert(None), advert("Headphones"), advert(name)]
    async with MoonBoard():
        assert radio.clients[0].device.name == name


async def test_uses_the_advertised_name_when_the_device_has_none(radio: Radio) -> None:
    radio.nearby = [advert(None, "MoonBoard A")]
    async with MoonBoard() as board:
        assert board.is_connected


async def test_no_board_nearby(radio: Radio) -> None:
    radio.nearby = [advert("My MoonBoard"), advert(None)]
    with pytest.raises(BoardNotFoundError, match="power"):
        await MoonBoard().connect()


async def test_discover_lists_only_boards(radio: Radio) -> None:
    radio.nearby = [advert("MoonBoard A"), advert("Headphones"), advert("MoonBoard B")]
    assert [device.name for device in await discover()] == [
        "MoonBoard A",
        "MoonBoard B",
    ]


async def test_connects_to_a_given_address_without_scanning(radio: Radio) -> None:
    radio.nearby = []
    async with MoonBoard("AA:BB:CC:DD:EE:FF"):
        assert radio.clients[0].device == "AA:BB:CC:DD:EE:FF"


# Connecting


async def test_prefers_nordic_uart(radio: Radio) -> None:
    radio.characteristics = {REDBEARLAB: ["write"], NORDIC: ["write-without-response"]}
    async with MoonBoard() as board:
        await board.clear()
    assert radio.writes == [(NORDIC, b"l##", False)]


async def test_waits_for_a_response_when_the_controller_needs_it(radio: Radio) -> None:
    radio.characteristics = {REDBEARLAB: ["write"]}
    async with MoonBoard() as board:
        await board.clear()
    assert radio.writes == [(REDBEARLAB, b"l##", True)]


async def test_rejects_the_pro_controller(radio: Radio) -> None:
    radio.characteristics, radio.services = {}, {PRO_SERVICE}
    with pytest.raises(UnsupportedControllerError, match="Pro"):
        await MoonBoard().connect()
    assert radio.clients[0].disconnects == 1


async def test_rejects_an_unknown_controller(radio: Radio) -> None:
    radio.characteristics = {}
    with pytest.raises(UnsupportedControllerError):
        await MoonBoard().connect()
    assert radio.clients[0].disconnects == 1


@pytest.mark.parametrize("error", [BleakError("no"), TimeoutError(), OSError("no")])
async def test_connection_failure(radio: Radio, error: Exception) -> None:
    radio.connect_error = error
    board = MoonBoard()
    with pytest.raises(BoardConnectionError):
        await board.connect()
    assert not board.is_connected


async def test_address_not_found(radio: Radio) -> None:
    radio.connect_error = BleakDeviceNotFoundError("AA:BB")
    with pytest.raises(BoardNotFoundError):
        await MoonBoard("AA:BB").connect()


async def test_connecting_twice_does_nothing(radio: Radio) -> None:
    async with MoonBoard() as board:
        await board.connect()
    assert len(radio.clients) == 1


async def test_can_connect_again_after_disconnecting(radio: Radio) -> None:
    board = MoonBoard()
    await board.connect()
    await board.disconnect()
    await board.connect()
    assert board.is_connected
    await board.disconnect()


# Showing holds


async def test_show(radio: Radio) -> None:
    async with MoonBoard() as board:
        await board.show([Hold.start("A1"), Hold.move("F18"), Hold.end("K18")])
    assert radio.received == b"l#S0,P90,E197#"


async def test_show_splits_long_frames(radio: Radio) -> None:
    async with MoonBoard() as board:
        await board.show(ELEVEN_HOLDS)
    assert [len(data) for _, data, _ in radio.writes] == [20, 20, 10]


async def test_show_uses_the_grid_and_the_flags(radio: Radio) -> None:
    async with MoonBoard(grid=Grid.MINI) as board:
        await board.show([Hold.start("B12")], flags=["D"])
    assert radio.received == b"~D*l#S12#"


async def test_invalid_holds_are_not_sent(radio: Radio) -> None:
    async with MoonBoard() as board:
        with pytest.raises(ProtocolError):
            await board.show([Hold.move("Z99")])
        assert board.is_connected
    assert radio.writes == []


async def test_show_needs_a_connection() -> None:
    with pytest.raises(BoardConnectionError, match="not connected"):
        await MoonBoard().show([])


async def test_disconnecting_leaves_the_wall_as_it_is(radio: Radio) -> None:
    async with MoonBoard() as board:
        await board.show([Hold.move("A1")])
    assert radio.received == b"l#P0#"


async def test_frames_are_paced(radio: Radio) -> None:
    pacing = Pacing(chunks_per_second=100, burst_chunks=3)
    async with MoonBoard(pacing=pacing) as board:
        for _ in range(3):
            await board.show(ELEVEN_HOLDS)
    first_chunks = radio.write_times[::3]
    gaps = [b - a for a, b in pairwise(first_chunks)]
    assert all(gap >= 0.029 for gap in gaps)


async def test_pacing_can_be_turned_off(radio: Radio) -> None:
    async with MoonBoard(pacing=None) as board:
        async with asyncio.timeout(1):
            for _ in range(50):
                await board.show(ELEVEN_HOLDS)
    assert len(radio.writes) == 150


async def test_concurrent_frames_do_not_mix(radio: Radio) -> None:
    async with MoonBoard(pacing=FAST) as board:
        await asyncio.gather(*(board.show(ELEVEN_HOLDS) for _ in range(5)))
    frame = b"l#P8,P27,P44,P63,P80,P99,P116,P135,P152,P171,P188#"
    assert radio.received == frame * 5


# When things go wrong


async def test_a_cancelled_frame_is_completed(radio: Radio) -> None:
    """Half a frame would make the controller misread the next one."""
    radio.write_gate = asyncio.Event()
    async with MoonBoard(pacing=FAST) as board:
        task = asyncio.create_task(board.show(ELEVEN_HOLDS))
        await asyncio.sleep(0.01)
        task.cancel()
        await asyncio.sleep(0.01)
        task.cancel()  # impatient callers do not break it either
        await asyncio.sleep(0.01)
        assert not task.done()
        radio.write_gate.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        await board.clear()
    assert radio.received.endswith(b"P188#l##")


async def test_a_frame_cancelled_while_waiting_is_not_sent(radio: Radio) -> None:
    async with MoonBoard(pacing=Pacing(chunks_per_second=10)) as board:
        await board.show([Hold.move("A1")])
        task = asyncio.create_task(board.show([Hold.move("A2")]))
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert radio.received == b"l#P0#"


async def test_a_failure_after_cancellation_is_not_reported_twice(radio: Radio) -> None:
    radio.write_hangs = True
    board = MoonBoard(write_timeout=0.05)
    await board.connect()
    task = asyncio.create_task(board.clear())
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not board.is_connected


async def test_a_radio_that_stops_answering(
    radio: Radio, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "DISCONNECT_TIMEOUT", 0.05)
    radio.write_hangs = radio.disconnect_hangs = True
    board = MoonBoard(write_timeout=0.05)
    await board.connect()
    async with asyncio.timeout(1):
        with pytest.raises(BoardConnectionError):
            await board.clear()
    assert not board.is_connected
    assert radio.clients[0].disconnects == 1


async def test_a_failed_write_closes_the_connection(radio: Radio) -> None:
    radio.write_error = BleakError("no")
    board = MoonBoard()
    await board.connect()
    with pytest.raises(BoardConnectionError) as caught:
        await board.clear()
    assert isinstance(caught.value.__cause__, BleakError)
    assert not board.is_connected
    assert radio.clients[0].disconnects == 1


async def test_disconnecting_can_take_longer_than_a_write(
    radio: Radio, caplog: pytest.LogCaptureFixture
) -> None:
    """On Linux a real controller takes about 2.5 seconds."""
    radio.disconnect_delay = 0.1
    async with MoonBoard(write_timeout=0.01):
        pass
    assert not radio.clients[0].is_connected
    assert caplog.records == []


async def test_disconnect_does_not_hang(
    radio: Radio, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_module, "DISCONNECT_TIMEOUT", 0.05)
    radio.disconnect_hangs = True
    board = MoonBoard()
    await board.connect()
    async with asyncio.timeout(1):
        await board.disconnect()
    assert not board.is_connected


async def test_disconnects_when_the_program_fails(radio: Radio) -> None:
    with pytest.raises(RuntimeError):
        async with MoonBoard():
            raise RuntimeError
    assert radio.clients[0].disconnects == 1


async def test_disconnect_without_a_connection() -> None:
    await MoonBoard().disconnect()


async def test_losing_the_link_is_reported(radio: Radio) -> None:
    lost: list[str] = []
    board = MoonBoard(on_disconnect=lambda: lost.append("lost"))
    await board.connect()
    radio.clients[0].drop()
    assert lost == ["lost"]
    assert not board.is_connected
    with pytest.raises(BoardConnectionError):
        await board.clear()


async def test_losing_the_link_while_waiting_to_send(radio: Radio) -> None:
    async with MoonBoard(pacing=Pacing(chunks_per_second=20)) as board:
        await board.clear()
        task = asyncio.create_task(board.clear())
        await asyncio.sleep(0.01)
        radio.clients[0].drop()
        with pytest.raises(BoardConnectionError):
            await task


async def test_a_requested_disconnection_is_not_reported(radio: Radio) -> None:
    lost: list[str] = []
    async with MoonBoard(on_disconnect=lambda: lost.append("lost")):
        pass
    assert lost == []


async def test_cancelling_the_connection_releases_the_controller(
    radio: Radio, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def slow_connect(self: FakeClient) -> None:
        self.is_connected = True
        await asyncio.sleep(3600)

    monkeypatch.setattr(FakeClient, "connect", slow_connect)
    task = asyncio.create_task(MoonBoard().connect())
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert radio.clients[0].disconnects == 1
