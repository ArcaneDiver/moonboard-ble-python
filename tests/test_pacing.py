from __future__ import annotations

import pytest

from moonboard_ble import Pacing


@pytest.mark.parametrize(
    "arguments",
    [{"chunks_per_second": 0}, {"burst_chunks": 0}, {"oversize_interval": -1}],
)
def test_invalid_pacing(arguments: dict[str, int]) -> None:
    with pytest.raises(ValueError, match=next(iter(arguments))):
        Pacing(**arguments)
