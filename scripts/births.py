#!/usr/bin/env python3
"""Makes src/empty_trap/births.csv: the year of birth of people in Wikidata (CC0) who died before 1950.

Kept: people with pages in 20 to 39 Wikimedia projects (known, but not famous), an English name that no one else on the
list has, and statements that all give the same year of birth, between 1400 and 1930. Wikidata changes, so a new
download will differ a little from the committed file, which is the one that every run used.

Usage: python scripts/births.py src/empty_trap/births.csv          (standard library only)
"""

import csv
import io
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ENDPOINT = "https://qlever.dev/api/wikidata"
QUERY = """
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX p: <http://www.wikidata.org/prop/>
PREFIX psv: <http://www.wikidata.org/prop/statement/value/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?p ?name ?birth ?precision ?death ?sites WHERE {
  ?p wdt:P31 wd:Q5 .
  ?p wikibase:sitelinks ?sites . FILTER(?sites >= 20 && ?sites < 40)
  ?p p:P569/psv:P569 ?v . ?v wikibase:timeValue ?birth . ?v wikibase:timePrecision ?precision .
  ?p wdt:P570 ?death .
  ?p rdfs:label ?name . FILTER(LANG(?name) = "en")
}"""
YEAR_PRECISION = 9


def year(time: str) -> int | None:
    m = re.match(r"(-?\d{4,})-", time)
    return int(m.group(1)) if m else None


def clean(rows: list[dict[str, str]]) -> list[tuple[str, str, int]]:
    people = defaultdict(list)
    for r in rows:
        people[r["p"].rsplit("/", 1)[1]].append(r)
    out = []
    for item, rs in people.items():
        born, died, names = {year(r["birth"]) for r in rs}, {year(r["death"]) for r in rs}, {r["name"] for r in rs}
        exact = all(int(r["precision"]) >= YEAR_PRECISION for r in rs)
        if len(born) != 1 or len(names) != 1 or None in born | died or not exact:
            continue
        (b,), (name,) = born, names
        if max(died) < 1950 and 1400 <= b <= 1930 and not re.search(r'[\d,()"]', name):
            out.append((item, name, b))
    count = Counter(name for _, name, _ in out)
    return sorted((p for p in out if count[p[1]] == 1), key=lambda p: int(p[0][1:]))


def fetch(request: urllib.request.Request, attempts: int = 12) -> str:
    """The service gives each client a budget of query time. When it is used up, wait for as long as the service
    asks."""
    for left in reversed(range(attempts)):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code != 429 or not left:
                raise
            wait = int(e.headers.get("Retry-After", 60)) + 5
            print(f"busy: trying again in {wait} s", flush=True)
            time.sleep(wait)
    raise AssertionError("unreachable")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    request = urllib.request.Request(
        f"{ENDPOINT}?{urllib.parse.urlencode({'query': QUERY})}",
        headers={"Accept": "text/csv", "User-Agent": "research-script/1.0"},
    )
    rows = list(csv.DictReader(io.StringIO(fetch(request))))
    people = clean(rows)
    with Path(sys.argv[1]).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["item", "name", "born"])
        w.writerows(people)
    print(f"{len(rows)} rows, {len(people)} people kept")


if __name__ == "__main__":
    main()
