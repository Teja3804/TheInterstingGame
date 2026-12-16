from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.config import load_settings
from tests.conftest import REPO_CONFIG


def test_repo_config_loads_and_has_twenty_stocks_per_market() -> None:
    settings = load_settings(REPO_CONFIG)
    # Only India is enabled; the US watchlist stays in watchlists.yaml, switched off.
    assert settings.enabled_markets == ["IN"] and list(settings.markets) == ["IN"]
    market = settings.markets["IN"]
    assert len(market.symbols) == 20 and len(set(market.symbols)) == 20
    assert market.relative_strength_benchmark in market.benchmarks
    assert market.hedge_instrument in market.every_symbol()
    assert settings.market_of("XLK") is None and settings.market_of("NOPE") is None
    assert all(s.endswith(".NS") for s in settings.markets["IN"].symbols)
    assert settings.paper.market == "IN" and settings.paper.start_capital == 5_000_000


def test_enabled_markets_filters_and_rejects_unknown(tmp_path: Path) -> None:
    for name in ("watchlists.yaml", "scoring.yaml", "risk.yaml"):
        shutil.copy(REPO_CONFIG / name, tmp_path / name)
    text = (REPO_CONFIG / "settings.yaml").read_text(encoding="utf-8")
    (tmp_path / "settings.yaml").write_text(
        text.replace("enabled_markets: [IN]", "enabled_markets: [IN, US]"), encoding="utf-8"
    )
    assert set(load_settings(tmp_path).markets) == {"IN", "US"}
    (tmp_path / "settings.yaml").write_text(
        text.replace("enabled_markets: [IN]", "enabled_markets: [XX]"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="unknown markets"):
        load_settings(tmp_path)
