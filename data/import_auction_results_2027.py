"""Build the read-only IPL archive from saved official results and sourced bid rows."""

import argparse
import json
import re
import unicodedata
from decimal import Decimal
from pathlib import Path

IPL = "https://www.iplt20.com"
CRICTRACKER = "https://www.crictracker.com/auction/ipl-auction"
SHORTLIST = f"{IPL}/cms/files/jot2qw8s50z1/1C2rzkzPKzoAooxX6DUxJ2/b633d1609992f6d5e4b1ba340ecf1be2/TATA_IPL_2027_Auction_List_16th_December.pdf"
HT_LIVE = "https://www.hindustantimes.com/cricket/ipl-auction-2027-live-updates-indian-premier-league-teams-csk-rcb-mi-rr-lsg-dc-kkr-pbks-gt-srh-today-december-16-goa-101797335202739.html"
HT_STATS = "https://www.hindustantimes.com/cricket/recordbreaking-bids-bargain-buys-and-millions-left-unspent-the-numbers-that-reveal-ipl-2027-auctions-hidden-story-101797428630494.html"
KNOWN_SINGLE_BIDS = {"vivekshelar", "rahulkumar"}
BID_COUNT_NOTES = {
    "trentboult": "CricTracker lists 17 bids; Hindustan Times reported 16.",
    "nehalwadhera": "CricTracker lists 45 bids; Hindustan Times reported 37.",
    "vikalptiwari": "CricTracker lists 28 bids; Hindustan Times reported 36.",
}
TEAMS = set("CSK DC GT KKR LSG MI PBKS RCB RR SRH".split())
# Different spellings accepted only when manually checked against the same
# reserve, winning team and final price. Keys and values use name_key().
BID_NAME_ALIASES = {
    "jhatavedhsubramanyan": "jhathavedhsubramanyan",
    "manvanthkumarl": "manvanthkumar",
    "onkartukaramtarmale": "onkartarmale",
}
OUTPUT = Path(__file__).resolve().parents[1] / "frontend/src/data/auction_results_2027.json"


def name_key(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).casefold())


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def money(crores):
    result = Decimal(str(crores)) * 100
    if result != result.to_integral_value():
        raise ValueError(f"Expected whole lakhs, got {crores} crore")
    return int(result)


def build(sold_path, unsold_path, history_path):
    histories = {}
    for entry in load(history_path):
        name, provider_id, team, reserve, price, bids = entry
        key = BID_NAME_ALIASES.get(name_key(name), name_key(name))
        if key in histories or not re.fullmatch(r"[a-f0-9]{24}", provider_id):
            raise ValueError(f"Duplicate or invalid history entry: {name}")
        histories[key] = (provider_id, team, reserve, price, bids)

    players = []
    for outcome, path in (("sold", sold_path), ("unsold", unsold_path)):
        data = load(path)["data"]
        if data["seasonYear"] != 2027 or data["auctionStatus"] != "completed":
            raise ValueError(f"Not a final IPL 2027 outcome export: {path}")
        for p in data["players"]:
            name = p["displayName"]
            lot = p.get("lotNo") or p.get("serialNo")
            country = p["nationality"]
            # The results feed omits Tawhid Hridoy's lot and mislabels his
            # nationality. The updated IPL shortlist identifies both.
            if outcome == "unsold" and name == "Tawhid Hridoy" and not lot:
                lot, country = 301, "Bangladesh"
            if p["status"] != outcome or not lot or not p.get("setNo"):
                raise ValueError(f"Missing lot/set or mismatched outcome: {name}")
            player = dict(lot=lot, name=name, country=country, set=p["setNo"],
                          reserveLakhs=money(p["basePrice"]), outcome=outcome)
            if outcome == "sold":
                team, price = p["soldTeam"]["shortName"], money(p["winningBid"])
                player.update(team=team, priceLakhs=price, bids=[])
                bid = histories.pop(name_key(name), None)
                if bid:
                    provider_id, bid_team, reserve, bid_price, rows = bid
                    if (bid_team, reserve, bid_price) != (team, player["reserveLakhs"], price):
                        raise ValueError(f"Bidding source disagrees with official result: {name}")
                    key = name_key(name)
                    if not rows and key in KNOWN_SINGLE_BIDS and price == reserve:
                        player.update(bids=[[team, price]], bidSource=HT_STATS,
                                      note="Official reserve-price win; CricTracker has no bid rows. Hindustan Times reports one accepted bid for each reserve-price sale.")
                        players.append(player)
                        continue
                    # The Beardman feed repeats one identical accepted bid.
                    if key == "mahlibeardman":
                        normalized = []
                        for row in rows:
                            if not normalized or normalized[-1] != row:
                                normalized.append(row)
                        if len(normalized) != len(rows) - 1:
                            raise ValueError(f"Unexpected duplicate count: {name}")
                        rows = normalized
                    amounts = [row[1] for row in rows]
                    if (not rows or rows[-1][:2] != [team, price]
                            or amounts[0] != reserve
                            or any(row[0] not in TEAMS or row[3] for row in rows)
                            or [i for i, row in enumerate(rows) if row[2]] != [len(rows) - 1]
                            or any(a >= b for a, b in zip(amounts, amounts[1:]))):
                        raise ValueError(f"Invalid order, amount or winner in bid history: {name}")
                    player.update(bids=[row[:2] for row in rows],
                                  bidSource=f"{CRICTRACKER}/auction-player-{provider_id}/")
                    if key in BID_COUNT_NOTES:
                        player.update(note=BID_COUNT_NOTES[key], crossCheckSource=HT_LIVE)
                    if key == "mahlibeardman":
                        player.update(note="One duplicated PBKS ₹3 crore row was removed.", crossCheckSource=HT_LIVE)
                else:
                    print(f"No verified bid history: {name}")
            players.append(player)

    if histories:
        raise ValueError(f"Unmatched histories: {sorted(histories)}")
    if len(players) != 295 or len({p["lot"] for p in players}) != 295:
        raise ValueError("Expected 295 distinct lots from the final shortlist")
    sales = [p for p in players if p["outcome"] == "sold"]
    if len(sales) != 68 or sum(p["priceLakhs"] for p in sales) != 22325:
        raise ValueError("Official auction counts or total spend do not reconcile")
    return dict(season=2027, date="2026-12-16", sources={
        "sold": f"{IPL}/auction/2027/sold",
        "unsold": f"{IPL}/auction/2027/unsold",
        "shortlist": SHORTLIST,
        "bidding": f"{CRICTRACKER}/",
    }, players=sorted(players, key=lambda p: p["lot"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sold", type=Path, help="Saved /api/bff/auction/2027/sold JSON")
    cli.add_argument("unsold", type=Path, help="Saved /api/bff/auction/2027/unsold JSON")
    cli.add_argument("histories", type=Path, help="Normalized CricTracker ledger, earliest bid first")
    cli.add_argument("--out", type=Path, default=OUTPUT)
    args = cli.parse_args()
    snapshot = build(args.sold, args.unsold, args.histories)
    header = {k: v for k, v in snapshot.items() if k != "players"}
    # One row per lot keeps diffs readable without repeating thousands of lines.
    encode = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    args.out.write_text(encode(header)[:-1] + ',\n"players":[\n' +
                        ",\n".join(map(encode, snapshot["players"])) + "\n]}\n", encoding="utf-8")
