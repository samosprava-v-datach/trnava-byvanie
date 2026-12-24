# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx", "xlrd"]
# ///
"""Write data/schools.json: capacity of kindergartens by year and the children in every school.

Run once a year, in December, when the state education centre (CVTI) publishes new files:
uv run scripts/schools.py 2026
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import httpx
import xlrd

OUT = Path(__file__).resolve().parent.parent / "data" / "schools.json"
SITE = "https://skoly-obce.cvtisr.sk/"
LISTS = {"kindergartens": "zoznam_materske_skoly.xls", "primary": "zoznam_zakladne-skoly.xls"}
TRNAVA = 506745  # code of the municipality
FIRST_YEAR = 2018  # capacity is known since then
FOUNDERS = {"5": "súkromná", "6": "cirkevná"}


def series(client: httpx.Client) -> list[dict]:
    """The table on the page Školy-obce, asked in the same way as its filter does it."""
    page = client.get(SITE + "data/materske-skoly/").raise_for_status().text
    config = json.loads(re.search(r"var SO_Config\s*=\s*({.*?});", page)[1])
    years, number, last = defaultdict(lambda: defaultdict(int)), 1, 1
    while number <= last:
        form = {"table": "materske_skoly", "token": config["token"], "filter[0][field]": "obec", "filter[0][type]": "like",
                "filter[0][value]": "Trnava", "page": str(number), "size": "40"}
        answer = client.post(config["ajax_url"], data=form).raise_for_status().json()
        last = answer["last_page"]
        for row in answer["data"]:
            if row["kod_obce"] == TRNAVA and int(row["rok"]) >= FIRST_YEAR:
                for ours, theirs in (("capacity", "kapacita_skol"), ("children", "deti"), ("applied", "ziadosti_o_prijatie"), ("refused", "zamietnute_ziadosti")):
                    if row[theirs] is not None:
                        years[int(row["rok"])][ours] += int(row[theirs])
        number += 1
    return [{"year": y, **{k: years[y].get(k) for k in ("capacity", "children", "applied", "refused")}} for y in sorted(years)]


def schools(body: bytes, year: int) -> list[dict]:
    sheet = xlrd.open_workbook(file_contents=body).sheet_by_index(0)
    head = [str(v) for v in sheet.row_values(1)]
    rows = [dict(zip(head, (str(v).strip() for v in sheet.row_values(i)))) for i in range(2, sheet.nrows)]
    found = [{
        "address": r["ulica"], "founder": FOUNDERS.get(r["zriadz"], "mestská"), "children": int(float(r["ziaci"])),
    } for r in rows if r["miesto"] == "Trnava" and r["okres"] == "207" and r["rok"] == str(year)]
    if len(found) < 10:
        raise SystemExit(f"only {len(found)} schools found, the format of the file has probably changed")
    return sorted(found, key=lambda s: (-s["children"], s["address"]))


def main() -> None:
    year = int(sys.argv[1])
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        data = {"year": year, "series": series(client)}
        for kind, name in LISTS.items():
            data[kind] = schools(client.get(f"{SITE}wp-content/uploads/{year}/12/{name}").raise_for_status().content, year)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(data["series"][-1], {kind: (len(data[kind]), sum(s["children"] for s in data[kind])) for kind in LISTS})


if __name__ == "__main__":
    main()
