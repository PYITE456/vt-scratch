"""Pulls Massachusetts Lottery scratch-ticket prize data and writes ma.json.

Runs once a day on GitHub. Uses only Python's standard library.
Two requests cover every game: one for all prize tiers, one for the game list
(which has each game's overall odds). If anything looks wrong it stops
WITHOUT touching ma.json, so the site keeps showing the last good data.
"""
import datetime
import json
import re
import sys
import urllib.request

PRIZES = "https://www.masslottery.com/api/v1/instant-game-prizes"
GAMES = "https://www.masslottery.com/api/v1/games"
SOURCE = "https://www.masslottery.com/tools/prizes-remaining"
MIN_GAMES = 20  # fewer than this means the feed changed or didn't load


def load(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept": "application/json",
    })
    return json.loads(urllib.request.urlopen(request, timeout=60).read().decode("utf-8"))


def odds_number(text):
    """'1 in 6.13' -> 6.13"""
    match = re.search(r"in\s*([\d,.]+)", str(text or ""))
    return float(match.group(1).replace(",", "")) if match else None


def build(prizes, games):
    odds_by_id = {g.get("id"): odds_number(g.get("odds")) for g in games}
    out = []
    for p in prizes:
        odds = odds_by_id.get(p.get("massGameID"))
        price = p.get("ticketCost")
        if not odds or not price:
            continue  # retired games drop out of the game list; skip them
        tiers = []
        for t in p.get("prizeTiers", []):
            amount = t.get("prizeAmount") or 0
            desc = (t.get("prizeDescription") or "").strip()
            if not amount:  # a few tiers come through as 0; read the amount from the label
                match = re.search(r"\$([\d,]+)", desc)
                amount = int(match.group(1).replace(",", "")) if match else 0
            total, left = t.get("totalPrizes") or 0, t.get("prizesRemaining") or 0
            if amount <= 0 or total <= 0 or left < 0 or left > total:
                continue
            plain = re.fullmatch(r"\$[\d,]+", desc) is not None
            tiers.append([amount, total, left, "" if plain else desc, 1 if t.get("type") == "TOP" else 0])
        if not tiers:
            continue
        tiers.sort(key=lambda x: -x[0])
        out.append({
            "no": p["massGameID"],
            "name": " ".join(str(p.get("gameName", "")).split()),
            "slug": p.get("gameIdentifier", ""),
            "price": price,
            "start": p.get("startDate", ""),
            "odds": odds,
            "tiers": tiers,
        })
    return out


def main():
    if len(sys.argv) > 2:  # test mode: read saved copies of the two feeds
        prizes = json.load(open(sys.argv[1], encoding="utf-8"))
        games = json.load(open(sys.argv[2], encoding="utf-8"))
    else:
        prizes, games = load(PRIZES), load(GAMES)

    out = build(prizes, games)
    if len(out) < MIN_GAMES and len(sys.argv) <= 2:
        sys.exit(f"Only found {len(out)} games; leaving ma.json unchanged.")

    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).date().isoformat()
    with open("ma.json", "w", encoding="utf-8") as f:
        json.dump({"source": SOURCE, "pulled": today, "games": out}, f, separators=(",", ":"))
    print(f"Wrote {len(out)} games for {today}.")


if __name__ == "__main__":
    main()
