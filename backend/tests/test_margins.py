"""NSE Clearing's margin files: reading, one a week, and storage."""

from __future__ import annotations

import datetime as dt
import io
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from app import nse as nightly
from app.providers import nse
from app.services import margins


def _span(names: list[str], price: float, scan: float) -> bytes:
    stock = (
        "<phyPf> <pfId>1</pfId> <pfCode>{}</pfCode> <phy> <p>{}</p> <scanRate> <r>1</r>"
        " <priceScan>{}</priceScan> <volScan>0.10</volScan> </scanRate> </phy> </phyPf>"
    )
    text = "<spanFile><priceScanDef/>" + "".join(stock.format(n, price, scan) for n in names)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("nsccl.spn", text + "<futPf><pfCode>X</pfCode></futPf></spanFile>")
    return out.getvalue()


def test_past_margins_are_read_once_a_week(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    names = [f"S{n}" for n in range(60)]
    asked: list[str] = []

    def get(path: str) -> bytes | None:
        asked.append(path[-14:-6])
        return None if "20240105" in path else _span(names, 1000.0, 142.0)

    monkeypatch.setattr(nse, "_get", get)
    state, out = tmp_path / "state", tmp_path / "out"
    state.mkdir()
    days = pd.bdate_range("2024-01-01", "2024-01-16").strftime("%Y-%m-%d")
    pd.DataFrame({"d": days}).to_parquet(state / "fut_2024.parquet")
    nightly.past_margins(state, 2024, out)
    found = margins.read(out)
    # Friday the 5th has no file, so Thursday's is taken.
    assert sorted(found["d"].unique()) == ["2024-01-04", "2024-01-12", "2024-01-16"]
    assert len(found) == 180 and (found["scan"] / found["p"]).iloc[0] == pytest.approx(0.142)
    asked.clear()
    margins.add(state, found)
    nightly.past_margins(state, 2024, tmp_path / "again")
    assert asked == []  # every week is stored

    margins.add(state, found[found["d"] == "2024-01-16"].assign(scan=200.0))
    again = margins.read(state)
    assert len(again) == 180 and set(again[again["d"] == "2024-01-16"]["scan"]) == {200.0}
    monkeypatch.setattr(nse, "_get", lambda _p: _span(names[:3], 1, 1))
    with pytest.raises(nse.NseError):
        nse.fetch_margins(dt.date(2024, 1, 2))
