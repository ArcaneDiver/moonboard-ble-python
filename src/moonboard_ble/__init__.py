"""Light up a MoonBoard LED system over Bluetooth Low Energy.

```python
import asyncio

from moonboard_ble import Hold, MoonBoard


async def main() -> None:
    async with MoonBoard() as board:
        await board.show([Hold.start("A5"), Hold.move("F9"), Hold.end("K18")])


asyncio.run(main())
```

`MoonBoard` is the client. The functions `encode_frame`, `decode_frame` and
`split_frame` give direct access to the protocol, without Bluetooth.
"""

from ._client import MoonBoard, discover
from ._errors import (
    BoardConnectionError,
    BoardNotFoundError,
    MoonBoardError,
    ProtocolError,
    UnsupportedControllerError,
)
from ._pacing import Pacing
from ._protocol import (
    Frame,
    Grid,
    Hold,
    HoldType,
    decode_frame,
    encode_frame,
    split_frame,
)

__all__ = [
    "BoardConnectionError",
    "BoardNotFoundError",
    "Frame",
    "Grid",
    "Hold",
    "HoldType",
    "MoonBoard",
    "MoonBoardError",
    "Pacing",
    "ProtocolError",
    "UnsupportedControllerError",
    "decode_frame",
    "discover",
    "encode_frame",
    "split_frame",
]
