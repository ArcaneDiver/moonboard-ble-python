"""Light a problem for ten seconds, then turn the wall off.

python examples/show_problem.py
"""

import asyncio

from moonboard_ble import Hold, MoonBoard

PROBLEM = [
    Hold.start("F5"),
    Hold.move("D9"),
    Hold.move("G11"),
    Hold.move("E14"),
    Hold.end("H18"),
]


async def main() -> None:
    async with MoonBoard() as board:
        await board.show(PROBLEM)
        await asyncio.sleep(10)
        await board.clear()


if __name__ == "__main__":
    asyncio.run(main())
