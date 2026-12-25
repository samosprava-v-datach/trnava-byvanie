"""Write site/index.html from data/housing.json and the files kept beside it."""

import json
import math
from datetime import date
from html import escape
from pathlib import Path

from update import street_key

ROOT = Path(__file__).resolve().parent.parent
CONTACT = "samosprava.data.opravy@gmail.com"  # public address for reported mistakes
CATALOGUE = "https://egov.trnava.sk/default.aspx?NavigationState=1100:0:"
LARGEST = 12
SPENDING = "https://samosprava-v-datach.github.io/trnava-crzp/"


def num(value: int) -> str:
    return f"{value:,}".replace(",", "\u00a0")


def signed(value: int) -> str:
    return ("+" if value > 0 else "−" if value < 0 else "") + num(abs(value))


def day(value: date) -> str:
    return f"{value.day}.\u00a0{value.month}.\u00a0{value.year}"


def plural(n: int, one: str, few: str, many: str) -> str:
    return f"{num(n)} {one if n == 1 else few if 2 <= n <= 4 else many}"


def short(name: str, size: int = 90) -> str:
    return name if len(name) <= size else name[:size].rsplit(" ", 1)[0].rstrip(" ,-–:") + "…"


def table(head: list[str], rows: list[list[str]]) -> str:
    cells = "".join(f"<tr><th scope=\"row\">{r[0]}</th>{''.join(f'<td>{c}</td>' for c in r[1:])}</tr>" for r in rows)
    return (f"<details><summary>Čísla v tabuľke</summary><div class=\"scroll\"><table class=\"numbers\"><thead><tr>"
            f"{''.join(f'<th>{h}</th>' for h in head)}</tr></thead><tbody>{cells}</tbody></table></div></details>")


def columns(rows: list[dict], label: str, running: int) -> str:
    """Stacked or diverging columns, hatched for the running year. Each row has `year`, `title` and `parts`: [(class, from, to)] in chart units."""
    low = min([0] + [part[1] for r in rows for part in r["parts"]])
    high = max(part[2] for r in rows for part in r["parts"])
    span = high - low
    place = lambda value: f"{(value - low) / span * 100:.2f}%"
    mark = lambda year: ' class="part"' if year == running else ""
    items = "".join(
        f"<li{mark(r['year'])} title=\"{escape(r['title'])}\"><span class=\"plot\">"
        + "".join(f"<i class=\"{c}\" style=\"bottom:{place(a)};height:{(b - a) / span * 100:.2f}%\"></i>" for c, a, b in r["parts"])
        + f"</span><span class=\"year\"><span>{str(r['year'])[:2]}</span>{str(r['year'])[2:]}</span></li>" for r in rows)
    zero = f"<span class=\"zero\" style=\"--zero:{(0 - low) / span:.4f}\"></span>" if low < 0 else ""
    return f"<div class=\"chart\" role=\"img\" aria-label=\"{escape(label)}\">{zero}<ol>{items}</ol></div>"


def finished_chart(years: list[dict], running: int) -> str:
    rows = [{"year": y["year"], "title": f"{y['year']}: {y['bd']} v bytových a {y['rd']} v rodinných domoch",
             "parts": [("a", 0, y["bd"]), ("b", y["bd"], y["bd"] + y["rd"])]} for y in years]
    return columns(rows, "Nové byty podľa roku, v bytových a rodinných domoch. Čísla sú v tabuľke pod grafom.", running)


def movement_chart(people: list[dict], running: int) -> str:
    rows = []
    for p in people:
        natural, moved = p["born"] - p["died"], p["arrived"] - p["left"]
        parts = [(c, min(v, 0), max(v, 0)) for c, v in (("b half", natural), ("a half right", moved))]
        rows.append({"year": p["year"], "parts": parts,
                     "title": f"{p['year']}: narodení mínus zomrelí {signed(natural)}, prisťahovaní mínus odsťahovaní {signed(moved)}"})
    return columns(rows, "Prirodzený prírastok a sťahovanie podľa roku. Čísla sú v tabuľke pod grafom.", running)


def ages_chart(ages: list[int]) -> str:
    groups = [(a, sum(ages[a:a + 5])) for a in range(0, 85, 5)] + [(85, sum(ages[85:]))]
    top = max(n for _, n in groups)
    return "<ul class=\"ages\">" + "".join(
        f"<li><span>{a}{'–' + str(a + 4) if a < 85 else ' a viac'}</span><span class=\"track\"><i style=\"width:{n / top * 100:.1f}%\"></i></span><b>{num(n)}</b></li>"
        for a, n in groups) + "</ul>"


def share(part: int, whole: int) -> int:
    return round(part / whole * 100)


CLASSES = {"kids": [12, 14, 16, 19], "seniors": [17, 25, 30, 34]}  # percent, about a fifth of the streets in each class
LABELLED = 150  # flats of a place whose name is on the map before zooming in
LABELS = [("Zátvor", 672, 120), ("Kopánka", 535, 137), ("Centrum", 512, 385), ("Prednádražie", 332, 490), ("Družba", 650, 364), ("Linčianska", 455, 673),
          ("Tulipán", 476, 586), ("Modranka", 762, 846), ("Prúdy", 806, 420)]


def map_section(data: dict, places: dict, schools: dict, first: int) -> str:
    level = lambda kind, value: sum(value >= limit for limit in CLASSES[kind])
    listed = {}
    for name, residents, kids, seniors in data["streets"]["listed"]:
        listed[street_key(name)] = (name, residents, share(kids, residents), share(seniors, residents))
    drawn = "".join(
        f"<path class=\"street\" d=\"{places['streets'][key]}\" data-name=\"{escape(name)}\" data-n=\"{residents}\" data-kids=\"{kids}\" data-seniors=\"{seniors}\""
        f" data-k=\"{level('kids', kids)}\" data-s=\"{level('seniors', seniors)}\"/>"
        for key, (name, residents, kids, seniors) in listed.items() if key in places["streets"])
    other = "".join(d for key, d in places["streets"].items() if key not in listed) + places["rest"]
    lost = [name for key, (name, *_) in listed.items() if key not in places["streets"]]
    spots = ""
    for site in sorted(data["sites"], key=lambda s: -(s["finished"] + s["left"])):
        place, total = places["sites"][site["name"]], site["finished"] + site["left"]
        whole, inner = (math.sqrt(n) * 0.95 + (3 if n else 0) for n in (total, site["finished"]))
        text = f"{site['name']}: " + ", ".join(
            ([f"od roku {first} dokončených {num(site['finished'])} bytov"] if site["finished"] else []) + ([f"povolených a nedokončených {num(site['left'])}"] if site["left"] else []))
        x, y = {"right": (whole + 5, 6), "left": (-whole - 5, 6), "below": (0, whole + 18)}[place["side"]]
        spots += (f"<g class=\"spot{'' if total >= LABELLED else ' minor'}\" style=\"--x:{place['at'][0]}px;--y:{place['at'][1]}px\" data-text=\"{escape(text)}\">"
                  + (f"<circle class=\"left\" r=\"{whole:.1f}\"/>" if site["left"] else "") + (f"<circle class=\"done\" r=\"{inner:.1f}\"/>" if site["finished"] else "")
                  + f"<text class=\"{place['side']}\" x=\"{x:.1f}\" y=\"{y:.1f}\">{escape(place['label'])} <tspan>{num(total)}</tspan></text></g>")
    pupils, taken = "", set()
    for kind, one in (("primary", "základná škola"), ("kindergartens", "materská škola")):
        for s in schools[kind]:
            x, y = places["schools"][s["address"]]
            text = f"{escape(s['address'])}, {s['founder']} {one}: {num(s['children'])} {'žiakov' if kind == 'primary' else 'detí'}"
            # A kindergarten in the building of a school stands beside its mark.
            shift = 16 if (x, y) in taken else 0
            taken.add((x, y))
            pupils += (f"<g class=\"school {kind}\" style=\"--x:{x}px;--y:{y}px\" data-text=\"{text}\">"
                       f"<circle cx=\"{shift}\" r=\"{10 if kind == 'primary' else 7}\"/></g>")
    legend = lambda kind, word: "<p class=\"legend\" data-for=\"" + kind + f"\"><span>{word}:</span>" + "".join(
        f"<span><i class=\"c{i}\"></i>{text}</span>" for i, text in enumerate(
            [f"menej ako {CLASSES[kind][0]}\u00a0%"] + [f"{a} až {b - 1}\u00a0%" for a, b in zip(CLASSES[kind], CLASSES[kind][1:])] + [f"{CLASSES[kind][-1]}\u00a0% a viac"])) + "</p>"
    names = "".join(f"<text x=\"{x}\" y=\"{y}\">{name}</text>" for name, x, y in LABELS)
    table_sites = table(["Miesto", f"Dokončené od roku {first}", "Povolené a nedokončené"],
                        [[escape(s["name"]), num(s["finished"]), num(s["left"])] for s in sorted(data["sites"], key=lambda s: -(s["finished"] + s["left"]))])
    return f"""<section id="mapa">
<h2>Mapa mesta</h2>
<fieldset class="modes"><legend class="sr">Čo má mapa ukázať</legend>
<label><input type="radio" name="mapa" value="kids" checked> Kde býva veľa detí</label>
<label><input type="radio" name="mapa" value="seniors"> Kde býva veľa seniorov</label>
<label><input type="radio" name="mapa" value="sites"> Nové byty</label>
<label><input type="radio" name="mapa" value="schools"> Škôlky a školy</label>
</fieldset>
<div class="map" data-mode="kids">
<svg viewBox="0 0 {places['width']} {places['height']}" role="img" aria-label="Mapa ulíc Trnavy. Rovnaké údaje sú v tabuľkách na tejto stránke.">
{"".join(f'<path class="{kind}" d="{d}"/>' for kind, d in places["ground"].items())}
<path class="other" d="{other}"/><path class="main" d="{places['main']}"/><path class="rail" d="{places['rail']}"/>
<g class="streets">{drawn}</g><g class="names">{names}</g><g class="spots">{spots}</g><g class="schools">{pupils}</g>
</svg>
<div class="zoom"><button type="button" data-zoom="in" aria-label="Priblížiť">+</button><button type="button" data-zoom="out" aria-label="Oddialiť">−</button></div>
</div>
<p class="picked" aria-live="polite">Ťuknite na ulicu alebo značku.</p>
{legend("kids", "Podiel detí")}{legend("seniors", "Podiel seniorov")}
<p class="legend" data-for="sites"><span><i class="a"></i>dokončené</span><span><i class="b"></i>povolené a nedokončené</span><span>väčší kruh znamená viac bytov, číslo je súčet</span></p>
<p class="legend" data-for="schools"><span><i class="b round"></i>materská škola</span><span><i class="a round"></i>základná škola</span><span>počet detí zobrazíte ťuknutím</span></p>
<p class="note">Farebné sú ulice s aspoň 50 obyvateľmi. {f"Na mape chýba {escape(', '.join(lost))}." if lost else ""} Poloha nových domov je približná a mapa ukazuje len väčšie projekty. Na mape nie sú povolené domy, ktorých presnú polohu nepoznáme, napríklad Zelený dvor na Špačinskej ceste. Mapa: © <a href="https://www.openstreetmap.org/copyright">prispievatelia OpenStreetMap</a>, ODbL.</p>
{table_sites}
</section>"""


def children_section(ages: list[int], schools: dict) -> str:
    small, middle = sum(ages[:3]), sum(ages[3:6])
    rows = schools["series"]
    last = rows[-1]
    now = sum(s["children"] for s in schools["kindergartens"])
    top = max(ages[:15])
    kids = "".join(f"<li title=\"{a} r.: {num(n)}\"><span class=\"plot\"><i class=\"{'b' if a < 3 else 'a'}\" style=\"bottom:0;height:{n / top * 100:.1f}%\"></i></span><span class=\"year\">{a}</span></li>" for a, n in enumerate(ages[:15]))
    high = max(r["capacity"] for r in rows)
    places = "".join(
        f"<li title=\"{r['year']}: {num(r['children'])} detí, {num(r['capacity'])} miest\"><span class=\"plot\"><i class=\"b half\" style=\"bottom:0;height:{r['capacity'] / high * 100:.1f}%\"></i>"
        f"<i class=\"a half right\" style=\"bottom:0;height:{r['children'] / high * 100:.1f}%\"></i></span><span class=\"year\"><span>20</span>{str(r['year'])[2:]}</span></li>" for r in rows)
    history = table(["Jeseň", "Miesta", "Deti", "Zamietnuté žiadosti za minulý školský rok"],
                    [[str(r["year"]), num(r["capacity"]), num(r["children"]), num(r["refused"])] for r in reversed(rows)])
    each = table(["Škola", "Zriaďovateľ", "Deti"], [
        [f"{word} {escape(s['address'])}", s["founder"], num(s["children"])] for kind, word in (("kindergartens", "MŠ"), ("primary", "ZŠ")) for s in schools[kind]])
    return f"""<section id="deti">
<h2>Deti, škôlky a školy</h2>
<p>V Trnave je prihlásených {num(middle)} detí vo veku 3 až 5 rokov, ale len {num(small)} mladších. Ak by sa nikto neprisťahoval ani neodsťahoval, o tri roky by detí v škôlkarskom veku bolo o {share(middle - small, middle)}\u00a0% menej.</p>
<p class="key"><span class="b">deti, ktoré do škôlky ešte len pôjdu</span><span class="a">staršie deti</span></p>
<div class="chart low" role="img" aria-label="Počet prihlásených detí podľa veku od 0 do 14 rokov"><ol>{kids}</ol></div>
<p class="note">Vek v rokoch, prihlásení obyvatelia. Nové byty môžu počty zmeniť.</p>
<h3>Miesta v materských školách</h3>
<p>Na jeseň {last["year"]} mali všetky trnavské škôlky spolu {num(last["capacity"])} miest a chodilo do nich {num(last["children"])} detí. Aj tak za predchádzajúci školský rok evidovali {num(last["refused"])} žiadostí zamietnutých pre nedostatok miesta. To nie je počet detí bez škôlky: jedno dieťa môže mať žiadosti vo viacerých školách a voľné miesto môže byť inde alebo v súkromnej škôlke.</p>
<p class="key"><span class="b">miesta</span><span class="a">deti</span></p>
<div class="chart low" role="img" aria-label="Miesta a deti v materských školách podľa roka. Čísla sú v tabuľke pod grafom."><ol>{places}</ol></div>
{history}
<h3>Kde sú deti teraz</h3>
<p>K 15. septembru {schools["year"]} bolo v {len(schools["kindergartens"])} materských školách {num(now)} detí a v {len(schools["primary"])} základných školách {num(sum(s["children"] for s in schools["primary"]))} žiakov. Patria k nim aj deti, ktoré do Trnavy dochádzajú.</p>
{each}
<p class="note">Zdroj: Centrum vedecko-technických informácií SR, <a href="https://skoly-obce.cvtisr.sk/data/materske-skoly/">Školy-obce</a> a <a href="https://www.cvtisr.sk/informacie-o-skolstve/registre/zoznamy-skol-a-skolskych-zariadeni">zoznamy škôl</a>. Údaje nezahŕňajú špeciálne školy. Kapacitu jednotlivých škôl zdroj neuvádza.</p>
</section>"""


def bars(rows: list[tuple[str, int]]) -> str:
    """Labels are HTML."""
    top = max(n for _, n in rows)
    return "<ul class=\"bars\">" + "".join(
        f"<li><span>{label}</span><span class=\"track\"><i style=\"width:{n / top * 100:.1f}%\"></i></span><b>{num(n)}</b></li>" for label, n in rows) + "</ul>"


def builders_section(built: dict, first: int, last: int) -> str:
    rows = built["large"]
    named = [(f"<a href=\"{SPENDING}dodavatel/{b['supplier']}/\">{escape(b['name'])}</a>" if b["supplier"] else escape(b["name"]), b["flats"]) for b in rows]
    three = sum(b["flats"] for b in rows[:3])
    return f"""<section>
<h2>Kto byty stavia</h2>
<p>Od roku {first} do roku {last} pribudlo v bytových domoch {num(built["total"])} bytov. Z toho {share(three, built["total"])}\u00a0% postavili traja najväčší stavebníci: {escape(", ".join(b["name"] for b in rows[:2]))} a {escape(rows[2]["name"])}.</p>
{bars(named)}
<p class="note">Stavebník je firma uvedená v rozhodnutí o užívaní, nie nevyhnutne dnešný vlastník bytov. Firmy s rovnakým názvom sme spojili, často ide o samostatnú firmu pre každý dom. Rovnaký názov nie je dôkaz, že majú spoločného majiteľa. Zobrazujeme firmy s aspoň 50 bytmi. Odkaz vedie na zmluvy, objednávky a faktúry firmy s mestom.</p>
</section>"""


def permits_section(rows: list[dict], updated: date) -> str:
    left = sum(p["flats"] - p["finished"] for p in rows)

    def state(p: dict) -> str:
        parts = ["schválený stavebný zámer" if p["plan"] else "stavebné povolenie"]
        if p["extended"]:
            parts.append(("platnosť predĺžená v rokoch " if len(p["extended"]) > 1 else "platnosť predĺžená v roku ") + " a ".join(map(str, p["extended"])))
        if p["finished"]:
            parts.append(f"dokončených {num(p['finished'])} z {num(p['flats'])}")
        return ", ".join(parts)

    cells = "".join(
        f"<tr><td>{p['year']}</td><td><strong>{escape(p['name'])}</strong><span class=\"meta\">{escape(' a '.join(p['companies']) or 'stavebník neuvedený')}</span>"
        f"<span class=\"meta\">{state(p)}</span></td><td>{num(p['flats'] - p['finished'])}</td></tr>" for p in rows)
    return f"""<section>
<h2>Čo je povolené a zatiaľ nedokončené</h2>
<p>Pri väčších bytových domoch úrad od roku 2018 povolil alebo schválil ešte <strong>{num(left)} bytov</strong>, pri ktorých sme do {day(updated)} nenašli rozhodnutie o užívaní.</p>
<table class="projects"><thead><tr><th>Rok</th><th>Stavba</th><th>Zostáva bytov</th></tr></thead><tbody>{cells}</tbody></table>
<p class="note">Z údajov sa nedá zistiť, či sa už stavia, či stavba stojí, ani prečo. Povolenia sme s dokončenými domami spojili ručne, zahŕňajú stavby s aspoň 20 bytmi. Pri stavebnom zámere môžu byť pred začatím stavby potrebné ďalšie kroky.</p>
</section>"""


def rentals_section(rentals: dict) -> str:
    groups = [(escape(g["name"]), sum(r[1] for r in g["rows"]), [r[2] for r in g["rows"] if r[2] is not None]) for g in rentals["groups"]]
    free_text = lambda values: num(sum(values)) if values else "neuvedené"
    addresses = table(["Adresa", "Byty", "Voľné"], [[escape(a), num(n), free_text([free] if free is not None else [])] for g in rentals["groups"] for a, n, free in g["rows"]])
    cells = "".join(f"<tr><td>{name}</td><td>{num(n)}</td><td>{free_text(free)}</td></tr>" for name, n, free in groups)
    return f"""<section>
<h2>Koľko bytov má mesto</h2>
<p>Mesto vlastnilo {day(date.fromisoformat(rentals["date"]))} <strong>{num(rentals["total"])} nájomných bytov</strong> a izieb. Voľných bolo {num(rentals["total_free"])}, časť z nich už čakala na schválenie Mestskou radou.</p>
<table class="rentals"><thead><tr><th>Druh</th><th>Byty</th><th>Voľné</th></tr></thead><tbody>{cells}</tbody></table>
{addresses}
<p class="note">Zdroj: <a href="{escape(rentals["source"])}">tabuľka voľných bytov na úradnej tabuli mesta</a>. Pri V. Clementisa 51 mesto počet voľných bytov neuvádza.</p>
</section>"""


def render(data: dict, rentals: dict, schools: dict, places: dict) -> str:
    updated = date.fromisoformat(data["updated"])
    running = updated.year
    years, people = data["flats"]["years"], data["population"]
    by_year = {p["year"]: p for p in people}
    # The ten newest finished years.
    first, last = running - 10, running - 1
    decade = [y for y in years if first <= y["year"] <= last]
    finished, houses = (sum(y[kind] for y in decade) for kind in ("bd", "rd"))
    before, now = by_year[first - 1]["residents"], by_year[last]["residents"]
    natural = sum(by_year[y]["born"] - by_year[y]["died"] for y in range(first, last + 1))
    moved = sum(by_year[y]["arrived"] - by_year[y]["left"] for y in range(first, last + 1))
    gained = [p["year"] for p in people if p["year"] < running and p["arrived"] > p["left"]]
    ages = data["ages"]
    unknown = sum(y["unknown"] for y in years)
    large = sorted((p for p in data["flats"]["large"] if p["year"] >= first), key=lambda p: (-p["flats"], -p["year"]))[:LARGEST]
    streets = data["streets"]
    peak = max((p for p in people), key=lambda p: p["born"])
    note = f"Rok {running} je šrafovaný, lebo ešte nie je celý. Údaje sú do {day(updated)}."

    flats_table = table(
        ["Rok", "V bytových domoch", "V rodinných domoch", "Spolu", "V stavebných povoleniach"],
        [[str(y["year"]), num(y["bd"]), num(y["rd"]), num(y["bd"] + y["rd"]), num(y["permits"])] for y in reversed(years)])
    people_table = table(
        ["Rok", "Obyvatelia", "Narodení", "Zomrelí", "Prisťahovaní", "Odsťahovaní"],
        [[str(p["year"])] + [num(p[k]) for k in ("residents", "born", "died", "arrived", "left")] for p in reversed(people)])
    projects = "".join(f"<tr><td>{p['year']}</td><td title=\"{escape(p['name'])}\">{escape(short(p['name']))}</td><td>{num(p['flats'])}</td></tr>" for p in large)
    street_rows = "".join(
        f"<tr><td>{escape(n)}</td><td>{num(r)}</td><td data-l=\"Deti\">{share(k, r)}\u00a0%</td><td data-l=\"Seniori\">{share(s, r)}\u00a0%</td></tr>"
        for n, r, k, s in streets["listed"])

    return f"""<!doctype html>
<html lang="sk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Byty a obyvatelia Trnavy</title>
<meta name="description" content="Koľko bytov v Trnave pribudlo, koľko ľudí je v meste prihlásených a ako sa mesto mení.">
<link rel="icon" href="logo/favicon.svg">
<link rel="stylesheet" href="samosprava.css">
<link rel="stylesheet" href="style.css">
<script src="theme.js"></script>
<script src="report.js" defer></script>
</head>
<body>
<a class="skip" href="#obsah">Preskočiť na obsah</a>
<header class="site-head"><div class="wrap"><img src="logo/logo.svg" alt=""><b><a href="https://samosprava-v-datach.github.io/">Samospráva v dátach</a></b><span class="name">Byty a obyvatelia Trnavy</span><small>neoficiálny projekt</small><a class="src" href="#zdroje">Odkiaľ sú údaje</a><a class="report" href="https://github.com/samosprava-v-datach/trnava-byvanie/issues/new?template=chyba.yml" target="_blank" rel="noopener">Nahlásiť chybu</a></div></header>
<main id="obsah">
<div class="wrap intro">
<h1>Bytov pribúda, prihlásených obyvateľov {"ubúda" if now < before else "tiež"}</h1>
<p class="lead">Od roku {first} do roku {last} stavebný úrad povolil užívať <strong>{num(finished)} nových bytov</strong> v bytových domoch. Obyvateľov s trvalým pobytom bolo na konci roka {last} o <strong>{num(abs(before - now))} {"menej" if now < before else "viac"}</strong> ako na konci roka {first - 1}.</p>
<dl class="figures">
  <div><dt>nových bytov v bytových domoch, {first} až {last}</dt><dd>{num(finished)}</dd></div>
  <div><dt>prihlásených obyvateľov k {day(updated)}</dt><dd>{num(people[-1]["residents"])}</dd></div>
  <div><dt>narodených v roku {last}, v roku {peak["year"]} ich bolo {num(peak["born"])}</dt><dd>{num(by_year[last]["born"])}</dd></div>
</dl>
<p class="note">Údaje nehovoria, prečo je to tak. Byt môže byť prázdny alebo prenajatý a ľudia, ktorí v Trnave bývajú bez trvalého pobytu, v počte chýbajú.</p>
</div>

<section>
<h2>Koľko bytov sa dokončilo</h2>
<p class="key"><span class="a">v bytových domoch</span><span class="b">v rodinných domoch v Trnave a v Zavare</span></p>
{finished_chart(years, running)}
<p>Od roku {first} do roku {last} pribudlo aj {num(houses)} bytov v rodinných domoch. Stavebný úrad je spoločný pre Trnavu a obec Zavar a pri väčšine rodinných domov miesto neuvádza, preto ich nevieme rozdeliť.</p>
<p class="note">Počítame byty z rozhodnutí, ktorými úrad povolil stavbu užívať. {note}</p>
{flats_table}
</section>

<section>
<h2>Najväčšie dokončené bytové domy od roku {first}</h2>
<table class="projects"><thead><tr><th>Rok</th><th>Stavba podľa rozhodnutia</th><th>Byty</th></tr></thead><tbody>{projects}</tbody></table>
</section>

{builders_section(data["builders"], first, last)}

{permits_section(data["permits"], updated)}

{rentals_section(rentals)}

<section>
<h2>Ako sa mení počet obyvateľov</h2>
<p>Od roku {first} do roku {last} ubudlo {num(abs(natural))} ľudí preto, že viac ľudí zomrelo, ako sa narodilo. Sťahovaním {"ubudlo" if moved < 0 else "pribudlo"} {num(abs(moved))}. {f"Od roku {people[0]['year']} sa viac ľudí prisťahovalo, ako odsťahovalo, len v rokoch {', '.join(map(str, gained[:-1]))} a {gained[-1]}." if len(gained) > 1 else ""}</p>
<p class="key"><span class="b">narodení mínus zomrelí</span><span class="a">prisťahovaní mínus odsťahovaní</span></p>
{movement_chart(people, running)}
<p class="note">Stĺpec pod čiarou znamená, že obyvateľov ubudlo. {note}</p>
{people_table}
</section>

<section>
<h2>Koľko rokov majú Trnavčania</h2>
<p>Detí do 3 rokov je {num(sum(ages[:3]))}, detí od 3 do 5 rokov {num(sum(ages[3:6]))}. Ľudí od 65 rokov je {num(sum(ages[65:]))}, teda {share(sum(ages[65:]), sum(ages))}\u00a0% obyvateľov.</p>
{ages_chart(ages)}
</section>

{children_section(ages, schools)}

{map_section(data, places, schools, first)}

<section>
<h2>Vaša ulica</h2>
<form id="ulice" role="search">
  <label>Názov ulice <input name="q" type="search" autocomplete="off"></label>
  <label>Zoradiť <select name="zoradit"><option value="1">Najviac obyvateľov</option><option value="2">Najvyšší podiel detí</option><option value="3">Najvyšší podiel seniorov</option><option value="0">Podľa názvu</option></select></label>
</form>
<p id="pocet" aria-live="polite">{plural(len(streets["listed"]), "ulica", "ulice", "ulíc")}</p>
<table class="streets"><thead><tr><th>Ulica</th><th>Obyvatelia</th><th>Deti</th><th>Seniori</th></tr></thead><tbody id="zoznam">{street_rows}</tbody></table>
<p class="more"><button type="button" id="viac" hidden>Zobraziť všetky ulice</button></p>
<p class="note">Deti sú ľudia v predproduktívnom veku a seniori v poproduktívnom veku, ako ich delí mesto. Hranice veku mesto pri týchto údajoch neuvádza. {plural(streets["small"].get("streets", 0), "ulica", "ulice", "ulíc")} s menej ako 50 obyvateľmi tu nie je, aby sa nedali spoznať jednotlivé domácnosti. {num(streets["without_address"])} ľudí je prihlásených na meste bez ulice.</p>
</section>

<section id="metodika" class="text">
<h2>Ako údaje čítať</h2>
<ul>
  <li><strong>Čo je nový byt.</strong> Byt v novom bytovom alebo rodinnom dome, alebo byt, ktorý vznikol prestavbou. Zmeny už existujúcich bytov nepočítame.</li>
  <li><strong>Trnava a Zavar.</strong> Stavebný úrad je <a href="https://uupv.sk/vystavba/zoznam-spolocnych-obecnych-uradov-a-obci">spoločný pre Trnavu a Zavar</a>. Rozhodnutia, ktoré spomínajú Zavar, sme vynechali. Pri väčšine rodinných domov a pri niekoľkých menších bytových domoch však miesto uvedené nie je, preto časť z nich môže stáť v Zavare. Roky 2006 a 2007 nezobrazujeme, lebo vtedy v Zavare vznikali aj veľké bytové domy.</li>
  <li><strong>Čo môže chýbať.</strong> Pri {plural(unknown, "dokončenej stavbe", "dokončených stavbách", "dokončených stavbách")} od roku {years[0]["year"]} úrad neuviedol počet bytov. Pri domoch dokončovaných po častiach sa môže byt zriedkavo opakovať.</li>
  <li><strong>Stavebné povolenia.</strong> Sú v tabuľke pod prvým grafom. K dokončeným bytom ich nepripočítavajte, ide o tie isté stavby v skoršom čase. Niektoré sa nikdy nepostavia.</li>
  <li><strong>Obyvatelia.</strong> Ide o ľudí s trvalým pobytom na konci roka.</li>
</ul>
<p>Mená súkromných osôb nezverejňujeme. Zo stavebníkov uvádzame len firmy pri väčších bytových domoch.</p>
</section>
</main>
<footer class="site-foot" id="zdroje"><div class="wrap">
<b>Samospráva v dátach</b>
<p class="note">Toto nie je oficiálna stránka mesta. Zdroj: <a href="{CATALOGUE}">otvorené dáta mesta Trnava</a> a ďalšie zdroje uvedené pri údajoch, licencia <a href="https://creativecommons.org/licenses/by/4.0/deed.sk">CC BY</a>. Údaje sme spočítali a upravili. Stiahnuté {day(updated)}.</p>
<ul><li><a href="https://samosprava-v-datach.github.io/municipal-tracker/">Hlasovania v mestách a krajoch</a></li><li><a href="https://samosprava-v-datach.github.io/trnava-crzp/">Výdavky mesta Trnava</a></li><li><a href="https://samosprava-v-datach.github.io/bratislava-crzp/">Výdavky mesta Bratislava</a></li><li><a href="https://samosprava-v-datach.github.io/bratislava-byvanie/">Byty a obyvatelia Bratislavy</a></li></ul>
<p>Našli ste chybu? Napíšte na <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>
</div></footer>
<script src="streets.js"></script>
<script src="map.js"></script>
</body>
</html>
"""


def main() -> None:
    load = lambda name: json.loads((ROOT / "data" / f"{name}.json").read_text("utf-8"))
    data, rentals = load("housing"), load("rentals")
    rows = [r for g in rentals["groups"] for r in g["rows"]]
    if (sum(r[1] for r in rows), sum(r[2] or 0 for r in rows)) != (rentals["total"], rentals["total_free"]):
        raise SystemExit("data/rentals.json does not add up to the totals of the city")
    (ROOT / "site" / "index.html").write_text(render(data, rentals, load("schools"), load("map")), encoding="utf-8")
    print("site/index.html written")


if __name__ == "__main__":
    main()
