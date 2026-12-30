"""The Bluetooth client."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine, Iterable
from dataclasses import dataclass
from types import TracebackType
from typing import Self

from bleak import BleakClient, BleakScanner
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from bleak.exc import BleakDeviceNotFoundError, BleakError

from ._errors import (
    BoardConnectionError,
    BoardNotFoundError,
    UnsupportedControllerError,
)
from ._pacing import Pacer, Pacing
from ._protocol import Grid, Hold, encode_frame, split_frame

NAME_PREFIX = "moonboard"
WRITE_CHARACTERISTICS = (
    "6e400002-b5a3-f393-e0a9-e50e24dcca9e",  # Nordic UART
    "713d0003-503e-4c75-ba94-3148f18d941e",  # RedBearLab
)
# BlueZ was measured to take about 2.5 seconds. Giving up early could leave the
# controller connected, and unreachable for everyone else.
DISCONNECT_TIMEOUT = 10.0
PRO_SERVICE = "7a112233-4455-6677-8899-aabbccddee01"
# How BLE failures surface: from bleak, from asyncio, or from the system.
RADIO_ERRORS = (BleakError, TimeoutError, OSError)

_log = logging.getLogger("moonboard_ble")
_DEFAULT_PACING = Pacing()


def _is_moonboard(device: BLEDevice, advertisement: AdvertisementData) -> bool:
    name = advertisement.local_name or device.name or ""
    return name.casefold().startswith(NAME_PREFIX)


async def discover(timeout: float = 5.0) -> list[BLEDevice]:
    """Return the MoonBoard controllers nearby.

    Args:
        timeout: How long to scan, in seconds.
    """
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    return [device for device, adv in found.values() if _is_moonboard(device, adv)]


@dataclass(frozen=True, slots=True)
class _Link:
    client: BleakClient
    characteristic: BleakGATTCharacteristic
    response: bool


class MoonBoard:
    """A MoonBoard LED controller.

    Use it as an asynchronous context manager, so that the connection is always
    closed:

    ```python
    async with MoonBoard() as board:
        await board.show([Hold.start("A5"), Hold.move("F9"), Hold.end("K18")])
    ```

    A controller whose client disappears without disconnecting can stay
    unreachable until its power is removed.

    Args:
        device: The controller, as returned by `discover`, or its address. By
            default, the first MoonBoard found.
        grid: The size of the board.
        pacing: How fast frames can be sent. `None` removes every limit, which is
            only safe with a controller that you know can take it.
        connect_timeout: Time limit to find the controller, and again to connect
            to it, in seconds.
        write_timeout: Time limit for each write, in seconds.
        on_disconnect: Called when the connection is lost. Not called after
            `disconnect`.
    """

    def __init__(
        self,
        device: BLEDevice | str | None = None,
        *,
        grid: Grid = Grid.STANDARD,
        pacing: Pacing | None = _DEFAULT_PACING,
        connect_timeout: float = 20.0,
        write_timeout: float = 2.0,
        on_disconnect: Callable[[], object] | None = None,
    ) -> None:
        self._device = device
        self._grid = grid
        self._pacer = Pacer(pacing) if pacing is not None else None
        self._connect_timeout = connect_timeout
        self._write_timeout = write_timeout
        self._on_disconnect = on_disconnect
        self._link: _Link | None = None
        # Held while connecting, disconnecting, or sending a frame: the chunks of
        # two frames must never mix.
        self._lock = asyncio.Lock()

    @property
    def is_connected(self) -> bool:
        """Whether the connection is open."""
        return self._link is not None

    async def connect(self) -> None:
        """Find the controller and connect to it. Does nothing if connected.

        Raises:
            BoardNotFoundError: The controller was not found.
            BoardConnectionError: The controller did not accept the connection.
            UnsupportedControllerError: The device speaks another protocol.
        """
        async with self._lock:
            if self._link is not None:
                return
            self._link = await self._open(self._device or await self._find())

    async def disconnect(self) -> None:
        """Close the connection. Does nothing if not connected.

        Frames that were already requested are sent first. The wall is not
        cleared: call `clear` before this method to turn it off.
        """
        async with self._lock:
            link, self._link = self._link, None
            if link is not None:
                await self._close(link.client)

    async def show(self, holds: Iterable[Hold], *, flags: Iterable[str] = ()) -> None:
        """Light some holds and turn off all the others.

        Waits for as long as needed to respect the pacing. Returning means that
        the frame was sent: the controller does not confirm that it was drawn.

        If the call is cancelled, a frame that has already started is completed
        first, because half a frame would corrupt the next one.

        Args:
            holds: The holds to light, in any order.
            flags: Configuration flags, for example `["D"]` to ask for the
                additional LEDs. Not known to work on official controllers.

        Raises:
            ProtocolError: A hold or flag is not valid. Nothing is sent.
            BoardConnectionError: The connection is closed, or was lost.
        """
        chunks = split_frame(encode_frame(holds, grid=self._grid, flags=flags))
        async with self._lock:
            now = asyncio.get_running_loop().time
            if self._pacer is not None:
                await asyncio.sleep(self._pacer.delay(now()))
            link = self._link
            if link is None:
                raise BoardConnectionError("not connected")
            if self._pacer is not None:
                self._pacer.started(len(chunks), now())
            await _finish(self._write(link, chunks))

    async def clear(self) -> None:
        """Turn off all the holds.

        Raises:
            BoardConnectionError: The connection is closed, or was lost.
        """
        await self.show(())

    async def __aenter__(self) -> Self:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.disconnect()

    async def _find(self) -> BLEDevice:
        device = await BleakScanner.find_device_by_filter(
            _is_moonboard, timeout=self._connect_timeout
        )
        if device is None:
            raise BoardNotFoundError(
                "no MoonBoard found: check that it is switched on and in range. If "
                "it was working a moment ago, disconnect its power and try again"
            )
        return device

    async def _open(self, device: BLEDevice | str) -> _Link:
        client = BleakClient(
            device, disconnected_callback=self._lost, timeout=self._connect_timeout
        )
        try:
            await client.connect()
            link = _choose_link(client)
        except BleakDeviceNotFoundError as error:
            raise BoardNotFoundError(f"device {device} not found") from error
        except RADIO_ERRORS as error:
            raise BoardConnectionError(f"cannot connect to {device}") from error
        except BaseException:  # unsupported, or cancelled half way through
            await self._close(client)
            raise
        _log.info("connected to %s", device)
        return link

    async def _write(self, link: _Link, chunks: list[bytes]) -> None:
        try:
            for chunk in chunks:
                async with asyncio.timeout(self._write_timeout):
                    await link.client.write_gatt_char(
                        link.characteristic, chunk, response=link.response
                    )
        except RADIO_ERRORS as error:
            # The controller may be holding half a frame: start afresh.
            self._link = None
            await self._close(link.client)
            raise BoardConnectionError("the connection was lost") from error

    async def _close(self, client: BleakClient) -> None:
        try:
            async with asyncio.timeout(DISCONNECT_TIMEOUT):
                await client.disconnect()
        except RADIO_ERRORS as error:
            _log.warning("the controller did not disconnect cleanly: %r", error)

    def _lost(self, client: BleakClient) -> None:
        if self._link is None or self._link.client is not client:
            return  # we asked for it
        self._link = None
        _log.warning("the connection was lost")
        if self._on_disconnect is not None:
            self._on_disconnect()


def _choose_link(client: BleakClient) -> _Link:
    for uuid in WRITE_CHARACTERISTICS:
        characteristic = client.services.get_characteristic(uuid)
        if characteristic is not None:
            response = "write-without-response" not in characteristic.properties
            return _Link(client, characteristic, response)
    if client.services.get_service(PRO_SERVICE) is not None:
        raise UnsupportedControllerError("the MoonBoard Pro protocol is not supported")
    raise UnsupportedControllerError("this device is not a known MoonBoard controller")


async def _finish(work: Coroutine[None, None, None]) -> None:
    """Await some work to the end, even if the caller is cancelled meanwhile."""
    task = asyncio.create_task(work)
    cancelled: asyncio.CancelledError | None = None
    while not task.done():
        try:
            await asyncio.wait([task])
        except asyncio.CancelledError as error:
            cancelled = error
    failure = task.exception()
    if cancelled is not None:
        raise cancelled
    if failure is not None:
        raise failure
