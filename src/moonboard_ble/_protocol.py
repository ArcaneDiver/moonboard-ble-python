"""The frame protocol: pure functions, no input or output.

Section numbers refer to the specification:
https://github.com/ArcaneDiver/moonboard-protocol/blob/main/SPEC.md
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum, StrEnum

from ._errors import ProtocolError

COLUMNS = "ABCDEFGHIJK"
CHUNK_SIZE = 20

_POSITION = re.compile(r"([A-K])([1-9][0-9]?)")
_FLAG = re.compile(r"[A-Z]")
_HOLD = r"[SPELRMF](?:0|[1-9][0-9]{0,2})"
_FRAME = re.compile(rf"(?:~([A-Z](?:,[A-Z])*)\*)?l#({_HOLD}(?:,{_HOLD})*)?#")


class HoldType(StrEnum):
    """The role of a hold, which decides its colour.

    `START`, `MOVE` and `END` work on every controller. The others are known to
    work only on controllers with DIY firmware.
    """

    START = "S"
    """Green."""
    MOVE = "P"
    """Blue."""
    END = "E"
    """Red."""
    LEFT = "L"
    """Violet. DIY firmware only."""
    RIGHT = "R"
    """Blue. DIY firmware only."""
    MATCH = "M"
    """Pink. DIY firmware only."""
    FOOT = "F"
    """Cyan. DIY firmware only."""


@dataclass(frozen=True, slots=True)
class Hold:
    """A hold to light.

    Attributes:
        position: Column and row as printed on the board, for example `"F7"`.
        type: The role of the hold.
    """

    position: str
    type: HoldType

    @classmethod
    def start(cls, position: str) -> Hold:
        """Return a start hold, lit in green."""
        return cls(position, HoldType.START)

    @classmethod
    def move(cls, position: str) -> Hold:
        """Return an intermediate hold, lit in blue."""
        return cls(position, HoldType.MOVE)

    @classmethod
    def end(cls, position: str) -> Hold:
        """Return an end hold, lit in red."""
        return cls(position, HoldType.END)


class Grid(Enum):
    """The size of the board. The value is the number of rows."""

    STANDARD = 18
    """The full-size MoonBoard, A1 to K18."""
    MINI = 12
    """The MoonBoard Mini, A1 to K12."""

    @property
    def rows(self) -> int:
        """Number of rows."""
        return self.value

    @property
    def size(self) -> int:
        """Number of holds."""
        return len(COLUMNS) * self.rows

    def index(self, position: str) -> int:
        """Return the LED index of a position.

        The LED strip starts at A1 and snakes up and down the columns
        (section 5).

        Raises:
            ProtocolError: The position is not on this board.
        """
        match = _POSITION.fullmatch(position)
        if match is None or int(match[2]) > self.rows:
            raise ProtocolError(
                f"invalid position {position!r}: expected A1 to K{self.rows}"
            )
        column, row = COLUMNS.index(match[1]), int(match[2]) - 1
        return column * self.rows + (row if column % 2 == 0 else self.rows - 1 - row)

    def position(self, index: int) -> str:
        """Return the position lit by an LED index.

        Raises:
            ProtocolError: The index is not on this board.
        """
        if not 0 <= index < self.size:
            raise ProtocolError(f"invalid index {index}: expected 0 to {self.size - 1}")
        column, offset = divmod(index, self.rows)
        row = offset if column % 2 == 0 else self.rows - 1 - offset
        return f"{COLUMNS[column]}{row + 1}"


@dataclass(frozen=True, slots=True)
class Frame:
    """The contents of a decoded frame.

    Attributes:
        holds: The holds that are lit, in the order in which they were sent.
        flags: The configuration flags, for example `("D",)`.
    """

    holds: tuple[Hold, ...]
    flags: tuple[str, ...] = ()


def encode_frame(
    holds: Iterable[Hold], *, grid: Grid = Grid.STANDARD, flags: Iterable[str] = ()
) -> str:
    """Encode holds as a frame (section 4).

    Args:
        holds: The holds to light, in any order. All the others are turned off.
        grid: The size of the board.
        flags: One-letter configuration flags, for example `["D"]`.

    Raises:
        ProtocolError: A position is not on the board or appears twice, or a flag
            is not valid.
    """
    types: dict[int, HoldType] = {}
    for hold in holds:
        index = grid.index(hold.position)
        if index in types:
            raise ProtocolError(f"position {hold.position} appears more than once")
        types[index] = HoldType(hold.type)

    flags = tuple(flags)
    for flag in flags:
        if not _FLAG.fullmatch(flag):
            raise ProtocolError(f"invalid flag {flag!r}: expected one letter, A to Z")

    config = f"~{','.join(flags)}*" if flags else ""
    body = ",".join(f"{types[index].value}{index}" for index in sorted(types))
    return f"{config}l#{body}#"


def decode_frame(frame: str, *, grid: Grid = Grid.STANDARD) -> Frame:
    """Decode a frame. Useful for tests, simulators and DIY controllers.

    Raises:
        ProtocolError: The frame is malformed, or lists an index that is not on
            the board or appears twice.
    """
    match = _FRAME.fullmatch(frame)
    if match is None:
        raise ProtocolError(f"malformed frame {frame!r}")
    holds = tuple(
        Hold(grid.position(int(token[1:])), HoldType(token[0]))
        for token in (match[2].split(",") if match[2] else ())
    )
    if len({hold.position for hold in holds}) != len(holds):
        raise ProtocolError(f"frame {frame!r} lists the same index twice")
    return Frame(holds, tuple(match[1].split(",")) if match[1] else ())


def split_frame(frame: str) -> list[bytes]:
    """Split a frame into the chunks to write, of 20 bytes at most (section 6)."""
    data = frame.encode("ascii")
    return [data[i : i + CHUNK_SIZE] for i in range(0, len(data), CHUNK_SIZE)]
