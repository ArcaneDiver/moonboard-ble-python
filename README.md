# moonboard-ble

[![PyPI](https://img.shields.io/pypi/v/moonboard-ble)](https://pypi.org/project/moonboard-ble/)
[![Python](https://img.shields.io/pypi/pyversions/moonboard-ble)](https://pypi.org/project/moonboard-ble/)
[![CI](https://github.com/ArcaneDiver/moonboard-ble-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ArcaneDiver/moonboard-ble-python/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/ArcaneDiver/moonboard-ble-python/blob/main/LICENSE)

Light up a MoonBoard LED system from Python, over Bluetooth Low Energy.

```python
import asyncio

from moonboard_ble import Hold, MoonBoard


async def main() -> None:
    async with MoonBoard() as board:
        await board.show([Hold.start("A5"), Hold.move("F9"), Hold.end("K18")])


asyncio.run(main())
```

- **Works with the original controller.** No extra hardware between you and the wall.
- **Looks after the controller.** Too much traffic makes it drop the connection and
  stay unreachable until its power is removed. The library paces itself to avoid that.
- **Small and typed.** One dependency, [bleak], and full type annotations.
- **Follows a written specification**, the [MoonBoard LED protocol][spec], and passes
  all of its test vectors.

## Installation

```console
pip install moonboard-ble
```

Requires Python 3.11 or later on Linux, macOS or Windows, and a Bluetooth adapter.

> [!NOTE]
> This is an early release. The protocol was measured on a real controller, but this
> library has so far been tested only against a simulated one. If you try it on a wall,
> please [say how it went][issues].

## Usage

### Choose a board

`MoonBoard()` connects to the first board it finds. When there are several, list them
and pick one:

```python
from moonboard_ble import MoonBoard, discover

boards = await discover()
async with MoonBoard(boards[0]) as board:
    ...
```

You can also pass an address, which skips the scan: `MoonBoard("AA:BB:CC:DD:EE:FF")`.
On macOS the system replaces addresses with its own identifiers, and those work too.

For a MoonBoard Mini, pass the grid: `MoonBoard(grid=Grid.MINI)`.

### Show holds

Every call to `show` replaces what is on the wall. `clear` turns it off.

| Hold | Colour |
| --- | --- |
| `Hold.start("A5")` | Green |
| `Hold.move("F9")` | Blue |
| `Hold.end("K18")` | Red |

Controllers with DIY firmware also understand `HoldType.LEFT`, `RIGHT`, `MATCH` and
`FOOT`. Whether official ones do is not known.

Disconnecting does not clear the wall.

### Animate

Call `show` in a loop. It waits when it needs to, so you cannot go too fast:

```python
for row in range(1, 19):
    await board.show(Hold.move(f"{column}{row}") for column in "ABCDEFGHIJK")
```

The controller takes about six frames per second of up to eleven or twelve holds.
Larger frames are followed by a pause of a second. If your controller can take more,
which is likely with DIY firmware, pass your own `Pacing`, or `pacing=None` to remove
the limits.

### Handle errors

Every exception derives from `MoonBoardError`.

| Exception | Meaning |
| --- | --- |
| `BoardNotFoundError` | No controller in range. If it was working a moment ago, disconnect its power |
| `BoardConnectionError` | The connection failed, was lost, or is not open |
| `UnsupportedControllerError` | The device speaks another protocol, such as the MoonBoard Pro |
| `ProtocolError` | A hold or a flag is not valid. Also a `ValueError` |

The library does not reconnect by itself. Pass `on_disconnect` to know when the link is
lost, and call `connect` when you want to try again.

### Exit cleanly

If your program dies with the connection open, the controller can stay unreachable until
its power is removed. `async with` covers exceptions and Ctrl+C. It does not cover
`SIGTERM`, which services and `timeout` use to stop a program. On Linux and macOS, turn
it into a normal cancellation:

```python
import asyncio
import signal


async def main() -> None:
    task = asyncio.current_task()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
    async with MoonBoard() as board:
        ...
```

### Use the protocol without Bluetooth

`encode_frame`, `decode_frame` and `split_frame` are plain functions. They are useful for
tests, simulators and DIY controllers:

```pycon
>>> from moonboard_ble import Hold, decode_frame, encode_frame
>>> encode_frame([Hold.start("A1"), Hold.end("K18")])
'l#S0,E197#'
>>> decode_frame("l#S0,E197#").holds[1].position
'K18'
```

## Supported controllers

| Controller | Status |
| --- | --- |
| Nordic UART, `MoonBoard A` | Supported |
| RedBearLab, first generation | Implemented from public descriptions, not tested on hardware |
| MoonBoard Pro | Not supported |

## Documentation

- [API reference](https://arcanediver.github.io/moonboard-ble-python/)
- [Examples](https://github.com/ArcaneDiver/moonboard-ble-python/tree/main/examples)
- [Protocol specification][spec]
- [Changelog](https://github.com/ArcaneDiver/moonboard-ble-python/blob/main/CHANGELOG.md)

Writing for the browser? There is a [TypeScript version][js].

## Contributing

See [CONTRIBUTING.md](https://github.com/ArcaneDiver/moonboard-ble-python/blob/main/CONTRIBUTING.md).

## License

[MIT](https://github.com/ArcaneDiver/moonboard-ble-python/blob/main/LICENSE).

This is an independent project. It is not affiliated with or endorsed by Moon Climbing.
MoonBoard is a trademark of its owner.

[bleak]: https://github.com/hbldh/bleak
[issues]: https://github.com/ArcaneDiver/moonboard-ble-python/issues
[js]: https://github.com/ArcaneDiver/moonboard-ble-js
[spec]: https://github.com/ArcaneDiver/moonboard-protocol
