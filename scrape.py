"""Pulls Vermont Lottery's outstanding-prizes table and writes data.json.

Runs once a day on GitHub. Uses only Python's standard library.
If the page can't be read or looks wrong, it stops WITHOUT touching
data.json, so the site keeps showing the last good data.
"""
import datetime
import json
import sys
import urllib.request
from html.parser import HTMLParser

SOURCE = "https://vtlottery.com/games/instant-tickets/outstanding-prizes"
MIN_GAMES = 20  # fewer than this means the page changed or didn't load


class TableReader(HTMLParser):
    """Collects each table row as a list of cells: (lines of text, first link)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell, self.href = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag == "td" and self.row is not None:
            self.cell, self.href = [""], None
        elif tag == "br" and self.cell is not None:
            self.cell.append("")
        elif tag == "a" and self.cell is not None and self.href is None:
            self.href = dict(attrs).get("href")

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None and self.row is not None:
            lines = [" ".join(x.split()) for x in self.cell]
            self.row.append(([x for x in lines if x], self.href))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[-1] += data


def number(text):
    return int(text.replace("$", "").replace(",", "").replace("%", "").strip())


def parse(html):
    reader = TableReader()
    reader.feed(html)
    games = []
    for row in reader.rows:
        if len(row) != 8:
            continue
        try:
            (price, _), (no, _), (name, href), (tiers, _), (left, _), (unclaimed, _), (sold, _), (tickets, _) = row
            tiers = [number(x) for x in tiers]
            left = [number(x) for x in left]
            if len(tiers) != len(left):
                continue
            href = href or ""
            games.append({
                "price": number(price[0]),
                "no": number(no[0]),
                "name": name[0],
                "url": href if href.startswith("http") else "https://vtlottery.com" + href,
                "tiers": tiers,
                "left": left,
                "unclaimed": number(unclaimed[0]),
                "sold": number(sold[0]),
                "tickets": number(tickets[0]),
            })
        except (ValueError, IndexError):
            continue
    return games


def main():
    if len(sys.argv) > 1:  # test mode: read a saved copy of the page
        html = open(sys.argv[1], encoding="utf-8").read()
    else:
        request = urllib.request.Request(SOURCE, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
            "Accept": "text/html",
        })
        html = urllib.request.urlopen(request, timeout=60).read().decode("utf-8", "replace")

    games = parse(html)
    if len(games) < MIN_GAMES:
        sys.exit(f"Only found {len(games)} games; leaving data.json unchanged.")
    for g in games:
        if not (g["price"] > 0 and g["tickets"] > 0 and 0 <= g["sold"] <= 100):
            sys.exit(f"Game {g['no']} has values that don't make sense; leaving data.json unchanged.")

    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).date().isoformat()
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump({"source": SOURCE, "pulled": today, "games": games}, f, separators=(",", ":"))
    print(f"Wrote {len(games)} games for {today}.")


if __name__ == "__main__":
    main()
