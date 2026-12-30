"""List the MoonBoard controllers nearby. Does not connect to them.

python examples/list_boards.py
"""

import asyncio

from moonboard_ble import discover


async def main() -> None:
    boards = await discover()
    for board in boards:
        print(board.address, board.name)
    print(f"{len(boards)} found")


if __name__ == "__main__":
    asyncio.run(main())
