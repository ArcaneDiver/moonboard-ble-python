"""Stream an animation: a line that climbs the wall.

Eleven holds take three chunks, which is the largest frame that a controller can be
streamed. `show` waits when needed, so this runs at six frames per second.

python examples/rising_line.py
"""

import asyncio

from moonboard_ble import Grid, Hold, MoonBoard


async def main() -> None:
    async with MoonBoard() as board:
        for row in range(1, Grid.STANDARD.rows + 1):
            await board.show(Hold.move(f"{column}{row}") for column in "ABCDEFGHIJK")
        await board.clear()


if __name__ == "__main__":
    asyncio.run(main())
