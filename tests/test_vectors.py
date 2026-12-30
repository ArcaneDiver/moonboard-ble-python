"""Conformance with the vectors published by the protocol specification."""

from __future__ import annotations

from typing import Any

import pytest

from moonboard_ble import (
    Grid,
    Hold,
    HoldType,
    Pacing,
    ProtocolError,
    decode_frame,
    encode_frame,
    split_frame,
)
from moonboard_ble._pacing import Pacer

from .conftest import case_id, load_vectors

ADDRESSING = load_vectors("addressing")
ENCODING = load_vectors("encoding")
PARSING = load_vectors("parsing")
PACING = load_vectors("pacing")


def grid_of(case: dict[str, Any]) -> Grid:
    return Grid[case["grid"].upper()]


def holds_of(case: dict[str, Any]) -> list[Hold]:
    return [Hold(h["position"], HoldType[h["type"].upper()]) for h in case["holds"]]


@pytest.mark.parametrize("name", ADDRESSING["grids"])
def test_addressing(name: str) -> None:
    grid, vector = Grid[name.upper()], ADDRESSING["grids"][name]
    assert grid.rows == vector["rows"]
    assert grid.size == len(vector["positions"])
    assert [grid.position(i) for i in range(grid.size)] == vector["positions"]
    assert [grid.index(p) for p in vector["positions"]] == list(range(grid.size))


@pytest.mark.parametrize("case", ADDRESSING["invalid_positions"], ids=repr)
def test_invalid_position(case: dict[str, Any]) -> None:
    with pytest.raises(ProtocolError, match="position"):
        grid_of(case).index(case["position"])


@pytest.mark.parametrize("case", ADDRESSING["invalid_indices"], ids=repr)
def test_invalid_index(case: dict[str, Any]) -> None:
    with pytest.raises(ProtocolError, match="index"):
        grid_of(case).position(case["index"])


@pytest.mark.parametrize("case", ENCODING["valid"], ids=case_id)
def test_encoding(case: dict[str, Any]) -> None:
    frame = encode_frame(holds_of(case), grid=grid_of(case), flags=case["flags"])
    assert frame == case["frame"]
    assert split_frame(frame) == [chunk.encode("ascii") for chunk in case["chunks"]]


@pytest.mark.parametrize("case", ENCODING["invalid"], ids=case_id)
def test_invalid_input(case: dict[str, Any]) -> None:
    with pytest.raises(ProtocolError):
        encode_frame(holds_of(case), grid=grid_of(case), flags=case["flags"])


@pytest.mark.parametrize("case", PARSING["valid"], ids=case_id)
def test_parsing(case: dict[str, Any]) -> None:
    frame = decode_frame(case["frame"], grid=grid_of(case))
    assert list(frame.holds) == holds_of(case)
    assert list(frame.flags) == case["flags"]


@pytest.mark.parametrize("case", PARSING["malformed"], ids=case_id)
def test_malformed_frame(case: dict[str, Any]) -> None:
    with pytest.raises(ProtocolError):
        decode_frame(case["frame"], grid=grid_of(case))


@pytest.mark.parametrize("case", PACING["cases"], ids=case_id)
def test_pacing(case: dict[str, Any]) -> None:
    pacing, parameters = Pacing(), PACING["parameters"]
    assert pacing.chunks_per_second == parameters["chunks_per_second"]
    assert pacing.burst_chunks == parameters["burst_chunks"]
    assert pacing.oversize_interval * 1000 == parameters["oversize_interval_ms"]

    pacer = Pacer(pacing)
    for frame in case["frames"]:
        now = frame["at_ms"] / 1000
        start = now + pacer.delay(now)
        pacer.started(frame["chunks"], start)
        assert start * 1000 == pytest.approx(
            frame["start_ms"], abs=PACING["tolerance_ms"]
        )
