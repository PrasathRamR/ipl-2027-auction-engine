"""Reproduce pre-auction forecasts from official IPL sold records and the 2027 list."""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor

ROOT = Path(__file__).resolve().parents[1]
YEARS = (2022, 2023, 2024, 2025, 2026)
MEGA = {2022, 2025}
ROLES = ("BATTER", "BOWLER", "ALL_ROUNDER", "WICKETKEEPER")
TEAMS = ("CSK", "DC", "GT", "KKR", "LSG", "MI", "PBKS", "RR", "RCB", "SRH")
SOURCES = {year: f"https://www.iplt20.com/auction/{year}" for year in YEARS}
EXPECTED_SALES = dict(zip(YEARS, (204, 80, 72, 182, 77)))


def normalized(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if c.isalnum())


def field(row, camel, snake):
    return row[camel] if camel in row else row[snake]


def role(row):
    return str(field(row, "role", "primary_role")).upper().replace("-", "_").replace(" ", "_")


def flag(row, camel, snake):
    return str(field(row, camel, snake)).lower() == "true"


def base(row):
    return round(row["basePrice"] * 100) if "basePrice" in row else int(row["base_price_lakhs"])


def sold(row):
    return round(row["winningBid"] * 100)


def name(row):
    return normalized(field(row, "displayName", "full_name"))


def features(row, previous, year):
    prices = previous.get(name(row), ())
    return [math.log1p(base(row)), flag(row, "capped", "is_capped"),
            flag(row, "isOverseas", "is_overseas"), year in MEGA,
            *(role(row) == key for key in ROLES), bool(prices),
            math.log1p(prices[-1]) if prices else 0,
            math.log1p(float(np.median(prices))) if prices else 0]


def fetch_rows(year, cache):
    if cache:
        html = (cache / f"{year}.html").read_text()
    else:
        with urlopen(SOURCES[year], timeout=30) as response:
            html = response.read().decode()
    for match in re.finditer(r"self\.__next_f\.push\((\[1,.*?\])\)</script>", html):
        payload = json.loads(match[1])[1]
        tag = re.search(r'"soldPlayers":\[', payload)
        if tag:
            rows, _ = json.JSONDecoder().raw_decode(payload[tag.end() - 1:])
            if len(rows) == EXPECTED_SALES[year] and all(r.get("status") == "sold" for r in rows):
                if len({name(r) for r in rows}) != len(rows):
                    raise ValueError(f"{year}: ambiguous player names")
                # Zero/missing reserve, invalid role or amount are not usable price examples.
                valid = [r for r in rows if 0 < base(r) <= sold(r) and role(r) in ROLES
                         and r["soldTeam"]["shortName"] in TEAMS]
                if not valid:
                    raise ValueError(f"{year}: no valid historical records")
                return valid
    raise ValueError(f"{year}: incomplete official sold list")


def price_matrix(history, fit_years, target, year, lookup_years=None):
    prev = defaultdict(list)
    x, y = [], []
    for season in sorted(lookup_years if lookup_years is not None else fit_years):
        rows = history[season]
        if season in fit_years:
            x.extend(features(r, prev, season) for r in rows)
            y.extend(math.log(sold(r) / base(r)) for r in rows)
        for r in rows:
            prev[name(r)].append(sold(r))
    z = [features(r, prev, year) for r in target]
    model_params = dict(n_estimators=90, learning_rate=.045, max_depth=2,
                        min_samples_leaf=15, random_state=27)
    models = [GradientBoostingRegressor(loss="quantile", alpha=q, **model_params).fit(x, y)
              for q in (.10, .25, .50, .75, .90)]
    # Sort crossed quantiles before calibration; the reserve is a strict floor.
    return np.sort(np.maximum(0, np.column_stack([m.predict(z) for m in models])), axis=1)


def calibrate(q, rows):
    truth = np.array([math.log(sold(r) / base(r)) for r in rows])
    errors = np.maximum(0, np.maximum(q[:, 0] - truth, truth - q[:, 4]))
    rank = math.ceil((len(rows) + 1) * .95)
    return float(np.sort(errors)[rank - 1])


def lakh_bounds(q, rows, correction):
    ret = []
    for (lo, q25, mid, q75, hi), row in zip(q, rows):
        b = base(row)
        ret.append([round(b * math.exp(mid)),
                    max(b, math.floor(b * math.exp(q25))), math.ceil(b * math.exp(q75)),
                    max(b, math.floor(b * math.exp(lo-correction))),
                    math.ceil(b * math.exp(hi+correction))])
    return np.array(ret)


def buyer_scores(history, row, years):
    comparable = Counter()
    overall = Counter()
    for season in years:
        weight = (.82 ** (max(years)-season)) * (.65 if season in MEGA else 1)
        for old in history[season]:
            team = old["soldTeam"]["shortName"]
            overall[team] += weight
            if role(row) == role(old) and flag(row, "isOverseas", "is_overseas") == flag(old, "isOverseas", "is_overseas"):
                comparable[team] += weight
    total = sum(overall.values())
    counts = [comparable[t] + 20 * overall[t] / total + 1 for t in TEAMS]
    return [round(x/sum(counts), 5) for x in counts]


def backtest(history):
    fit, cal, test = (2022, 2023), 2024, 2026
    validation = history[cal]
    padding = calibrate(price_matrix(history, fit, validation, cal), validation)
    rows = history[test]
    price = lakh_bounds(price_matrix(history, fit, rows, test, (2022, 2023, 2024, 2025)), rows, padding)
    truth = np.array([sold(r) for r in rows])
    n = len(rows)
    def hits(lo, hi):
        return int(np.sum((price[:,lo] <= truth) & (truth <= price[:,hi])))
    team_rank = []
    for row in rows:
        scores = buyer_scores(history, row, (2022, 2023, 2024, 2025))
        order = sorted(range(len(TEAMS)), key=lambda i: (-scores[i], TEAMS[i]))
        team_rank.append(order.index(TEAMS.index(row["soldTeam"]["shortName"])) + 1)
    return {"season":test, "price_fit_seasons":list(fit), "calibration_season":cal, "n_sold":n,
            "typical_hits":hits(1,2), "wide_hits":hits(3,4),
            "typical_median_width_lakhs":float(np.median(price[:,2]-price[:,1])),
            "wide_median_width_lakhs":float(np.median(price[:,4]-price[:,3])),
            "median_absolute_error_lakhs":float(np.median(abs(price[:,0]-truth))),
            "base_median_absolute_error_lakhs":float(np.median(abs(np.array([base(r) for r in rows])-truth))),
            "historical_team_top1_hits":team_rank.count(1),
            "historical_team_top3_hits":sum(r<=3 for r in team_rank)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html-cache", type=Path, help="Optional directory containing 2022.html through 2026.html")
    args = parser.parse_args()
    history = {year: fetch_rows(year, args.html_cache) for year in YEARS}
    with (ROOT / "data/players_2027_shortlist.csv").open(newline="") as f:
        target = list(csv.DictReader(f))
    fit = YEARS[:-1]
    cal = history[2026]
    correction = calibrate(price_matrix(history, fit, cal, 2026), cal)
    result = lakh_bounds(price_matrix(history, fit, target, 2027, YEARS), target, correction)
    forecasts = {}
    for row, bounds in zip(target, result.tolist()):
        lot = str(int(row["lot_number"]))
        if lot in forecasts:
            raise ValueError(f"Duplicated lot {lot}")
        forecasts[lot] = {"name":row["full_name"], "base":base(row), "price":bounds,
                          "team_prior":buyer_scores(history, row, YEARS)}
    output = {"version":"2027-preauction-v1", "teams":list(TEAMS), "backtest":backtest(history),
              "production_price_fit_seasons":list(fit), "production_calibration_season":2026,
              "history_counts":{y:len(r) for y,r in history.items()}, "sources":SOURCES, "lots":forecasts}
    dest = ROOT / "frontend/src/data/auction_forecasts_2027.json"
    dest.write_text(json.dumps(output, ensure_ascii=False, separators=(",",":"))+"\n")
    print(json.dumps({**output["backtest"], "forecast_lots":len(forecasts), "history":output["history_counts"]}, indent=2))


if __name__ == "__main__":
    main()
