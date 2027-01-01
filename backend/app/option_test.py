"""The past test of the four accounts that sell options (BACKTEST), for anyone to repeat:

    python -m app.option_test --state ../nse-state --history ../nse-options --out ../nse-state

`--state`: branch nse-data (futures, scores, events, margins). `--history`: branch nse-options
(strikes). Writes `option-tests.json` (what the page shows) and `option-trades.parquet` (every trade
of the main run).
Workflow "Past test of the option accounts" does the same on GitHub."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from app.api.deps import get_options
from app.config import get_settings
from app.core import ranker
from app.services import events_model, nse_model, option_history, world_model
from app.services.option_prices import TESTS_FILE

logger = logging.getLogger(__name__)

REPEATS = 8  # with slightly changed scores, as in the futures test
SHAKE = 0.15
WHOLE = ("avg_month", "recent_month", "worst_month", "worst_fall")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=REPEATS)
    args = parser.parse_args()
    cfg = get_settings().futures
    assert cfg is not None and cfg.world is not None and cfg.events is not None
    data = nse_model.load(args.state)
    contracts = nse_model.load_contracts(data, nse_model.futures_table(args.state), args.state)
    plain = nse_model.stored_scores(args.state)
    wide = world_model.stored(args.state, plain, cfg.world.weight)
    scores = {
        "plain": plain,
        "world": wide,
        "events": events_model.mark(cfg.events, args.state, data, plain).scores,
        "world-events": events_model.mark(cfg.events, args.state, data, wide).scores,
    }
    recent = cfg.exits.recent_from.isoformat()[:7]
    first = pd.Timestamp("2012-02-01")
    accounts, trades, last = {}, [], ""
    for name, service in get_options().items():
        values = scores[name].loc[first:]
        spread, found = values.std(axis=1), []
        for turn in range(args.repeats + 1):
            noise = np.random.default_rng(100 + turn).normal(0, SHAKE, values.shape) * (turn > 0)
            shaken = values + pd.DataFrame(noise, values.index, values.columns).mul(spread, axis=0)
            prices = option_history.PastPrices(contracts, args.history)
            made = option_history.replay(service.rules, contracts, prices, ranker.ranks(shaken))
            if turn == 0:
                trades.append(pd.DataFrame([asdict(f) for f in made.fills]).assign(account=name))
                last = made.points[-1].date
            else:
                found.append(option_history.measure(made, service.rules.capital, recent))
            logger.info("%s, run %d of %d", name, turn + 1, args.repeats + 1)
        mean = {k: float(np.mean([f[k] for f in found])) for k in found[0]}
        accounts[name] = {k: round(v) for k, v in mean.items()} | {
            "low": round(min(f["avg_month"] for f in found)),
            "high": round(max(f["avg_month"] for f in found)),
        }
        print(name, accounts[name])
    made_on = dt.datetime.now(dt.UTC).date().isoformat()
    body: dict[str, object] = {"made_on": made_on, "first": first.date().isoformat(), "last": last}
    body |= {"repeats": args.repeats, "accounts": accounts}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / TESTS_FILE).write_text(json.dumps(body, indent=1), encoding="utf-8")
    pd.concat(trades, ignore_index=True).to_parquet(args.out / "option-trades.parquet", index=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
