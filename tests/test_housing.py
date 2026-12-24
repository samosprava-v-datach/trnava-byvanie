import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build
import update

TODAY = date(2026, 12, 24)


def building(flats, kind="Kolaudačné konanie", character="BD-novostavba", name="Bytový dom", day="01.02.2024", decision="KR",
             investor="", key="K1"):
    return {"Typ správ. konania": kind, "Druh správ. konania": decision, "Názov stav. objektu": name,
            "Charakter stav. objektu": character, "Počet bytov": flats, "Dátum rozhod.": day,
            "Investor (meno, IČO)": investor, "Konanie": key}


def year(rows, wanted=2024):
    return next(y for y in update.flats(rows, TODAY)["years"] if y["year"] == wanted)


class Flats(unittest.TestCase):
    def test_finished_flats_and_permits_are_kept_apart(self):
        found = year([building("10"), building("2", character="RD-novostavba"), building("30", kind="Stavebné konanie")])
        self.assertEqual((found["bd"], found["rd"], found["permits"]), (10, 2, 30))

    def test_only_new_flats_count(self):
        rows = [building("40", character="BD-zmena stavby"), building("5", kind="Odstránenie stavby"), building("7", kind="Územné konanie"),
                building("9", kind="Stavebné konanie", decision="SP-predĺženie platnosti stavebného povolenia")]
        self.assertEqual(year(rows), {"year": 2024, "bd": 0, "rd": 0, "permits": 0, "unknown": 0})

    def test_zavar_and_the_mixed_years_are_left_out(self):
        found = update.flats([building("60", name="360 BJ Výhon - ZAVAR"), building("117", day="11.08.2007")], TODAY)
        self.assertEqual((found["elsewhere"], found["large"], sum(y["bd"] for y in found["years"])), (60, [], 0))

    def test_missing_count_is_reported(self):
        self.assertEqual(year([building("")])["unknown"], 1)

    def test_family_houses_are_never_named(self):
        self.assertEqual(update.flats([building("80", character="RD-novostavba", name="Jana Vzorová")], TODAY)["large"], [])


class Companies(unittest.TestCase):
    def test_persons_are_dropped_and_company_names_stay_whole(self):
        for text, names in (
            ("Jana Vzorová, Stavba Invest a.s. (IČO: 45715653)", ["Stavba Invest a.s."]),
            ("Arboria BD6, s. r. o. (IČO: 50644670)", ["Arboria BD6, s. r. o."]),
            ("EMPARK, s.r.o. (IČO: 36238813), AJ GROUP, s.r.o. (IČO: 35947322)", ["EMPARK, s.r.o.", "AJ GROUP, s.r.o."]),
            ("Orolská záhrada s.r.o., (IČO: 55969801)", ["Orolská záhrada s.r.o."]),
            ("Jana Vzorová", []), ("Jana Vzorová (IČO: 45715653)", []),
        ):
            self.assertEqual([n for n, _ in update.companies(text)], names)

    def test_builders_are_grouped_and_small_ones_are_not_named(self):
        found = update.builders([
            building("30", investor="Arboria BD1, s.r.o. (IČO: 50644670)"), building("40", investor="Arboria BD2, s.r.o. (IČO: 50644572)"),
            building("49", investor="Malá, s.r.o. (IČO: 45715653)"), building("90", investor="Jana Vzorová"),
            building("500", day="01.02.2026", investor="Nová, s.r.o. (IČO: 45715653)")], TODAY)
        self.assertEqual(found, {"total": 209, "large": [{"name": "Arboria", "icos": ["50644572", "50644670"], "flats": 70}]})


class Permits(unittest.TestCase):
    PERMIT = building("100", kind="Stavebné konanie", decision="SP-stavebné povolenie", key="P", investor="Stavba, s.r.o. (IČO: 45715653)")
    PART = building("40", key="F", day="01.02.2025")
    LONGER = building("", kind="Stavebné konanie", decision="SP-predĺženie platnosti stavebného povolenia", key="E", day="01.02.2026", investor="Jana Vzorová")

    def review(self, complete=False, reviewed=()):
        return {"projects": [{"name": "Dom", "permit": "P", "finished": ["F"], "extended": ["E"], "complete": complete}], "reviewed": list(reviewed)}

    def test_partly_finished_project(self):
        found, = update.permits([self.PERMIT, self.PART, self.LONGER], self.review())
        self.assertEqual((found["flats"], found["finished"], found["extended"], found["companies"]), (100, 40, [2026], ["Stavba, s.r.o."]))

    def test_finished_project_is_not_listed(self):
        self.assertEqual(update.permits([self.PERMIT, self.PART, self.LONGER], self.review(complete=True)), [])

    def test_a_new_decision_stops_the_update_until_it_is_reviewed(self):
        for new in (building("", key="N"), building("20", kind="Stavebné konanie", decision="SP-stavebné povolenie", key="N"), self.LONGER | {"Konanie": "N"}):
            rows = [self.PERMIT, self.PART, self.LONGER, new]
            with self.assertRaises(update.Rejected):
                update.permits(rows, self.review())
            self.assertEqual(len(update.permits(rows, self.review(reviewed=["N"]))), 1)

    def test_a_decision_missing_from_the_export_is_reported(self):
        with self.assertRaises(update.Rejected):
            update.permits([self.PERMIT, self.PART], self.review())


class Sites(unittest.TestCase):
    ROWS = [building("60", key="A"), building("40", key="B")]
    LEFT = [{"name": "Dom", "flats": 100, "finished": 30}]

    def places(self, finished=("A", "B"), projects=("Dom",), unplaced=()):
        return {"sites": [{"name": "Miesto", "finished": list(finished), "projects": list(projects)}], "unplaced": list(unplaced)}

    def test_flats_of_a_place(self):
        self.assertEqual(update.sites(self.ROWS, self.places(), self.LEFT), [{"name": "Miesto", "finished": 100, "left": 70}])

    def test_a_large_building_or_project_without_a_place_stops_the_update(self):
        for places in (self.places(finished=["B"]), self.places(projects=[])):
            with self.assertRaises(update.Rejected):
                update.sites(self.ROWS, places, self.LEFT)
        self.assertEqual(update.sites(self.ROWS, self.places(projects=[], unplaced=["Dom"]), self.LEFT)[0]["left"], 0)

    def test_street_names_of_both_sources_match(self):
        for city, osm in (("Ulica Vladimíra Clementisa", "Vladimíra Clementisa"), ("Dobšinského ulica", "Dobšinského"), ("Ulica gen.Goliána", "Gen. Goliána")):
            self.assertEqual(update.street_key(city), update.street_key(osm))
        self.assertNotEqual(update.street_key("Zelenečská ulica"), update.street_key("Zelená ulica"))


class Streets(unittest.TestCase):
    def test_small_streets_are_not_listed(self):
        row = lambda name, n: {"Ulica": name, "Na trvalom pobyte": n, "V predproduktívnom veku": "1", "V poproduktívnom veku": "2"}
        found = update.streets([row("Malá", "49"), row("Veľká", "1 050"), row("* mesto Trnava", "3 004")])
        self.assertEqual(found, {"listed": [["Veľká", 1050, 1, 2]], "small": {"streets": 1, "residents": 49}, "without_address": 3004})


class BrokenExports(unittest.TestCase):
    def test_error_page_and_missing_column_are_rejected(self):
        for body in (b"<html><p>chyba", b"<ds><column name='Vek' /><row col_0='1' /></ds>"):
            with self.assertRaises(update.Rejected):
                update.rows("ages", body)

    def test_totals_that_do_not_fit_are_rejected(self):
        person = {"year": 2026, "residents": 10, "born": 0, "died": 0, "arrived": 0, "left": 0}
        good = {"population": [person], "ages": [10], "rows": {"ages": 100}}
        update.check(good, {"rows": {"ages": 100}})
        for bad, old in ((good | {"ages": [9]}, None), (good, {"rows": {"ages": 200}})):
            with self.assertRaises(update.Rejected):
                update.check(bad, old)


class Page(unittest.TestCase):
    def test_headline_uses_ten_finished_years_and_escapes_names(self):
        people = [{"year": y, "residents": 1000 - y + 2015, "born": 1, "died": 2, "arrived": 3, "left": 3} for y in range(2015, 2027)]
        flats = update.flats([building("100", name="Dom <b>"), building("50", day="01.02.2026"), building("70", day="01.02.2015")], TODAY)
        data = {"updated": "2026-12-24", "flats": flats, "population": people,
                "builders": {"total": 100, "large": [{"name": n, "flats": 30, "supplier": s} for n, s in (("A & B", "45715653"), ("C", None), ("D", None))]},
                "permits": update.permits([Permits.PERMIT, Permits.PART, Permits.LONGER], Permits().review()), "ages": [1] * 90,
                "streets": {"listed": [["Hlavná", 100, 10, 25]], "small": {"streets": 2}, "without_address": 5}}
        rentals = {"date": "2026-12-01", "source": "https://example.sk", "total": 30, "total_free": 1,
                   "groups": [{"name": "Prvé", "rows": [["Ulica 1", 10, 1]]}, {"name": "Druhé", "rows": [["Ulica 2", 20, None]]}]}
        data["sites"] = [{"name": "Miesto <i>", "finished": 100, "left": 70}]
        schools = {"year": 2026, "series": [{"year": 2025, "capacity": 200, "children": 150, "applied": 90, "refused": 40}],
                   "kindergartens": [{"address": "Hlavná 1", "founder": "mestská", "children": 30}], "primary": [{"address": "Hlavná 2", "founder": "cirkevná", "children": 90}]}
        places = {"width": 1000, "height": 1000, "rest": "M0 0L1 1", "rail": "", "main": "", "ground": {"homes": "M0 0L9 0L9 9Z"}, "streets": {"hlavna": "M5 5L9 9"},
                  "schools": {"Hlavná 1": [1, 2], "Hlavná 2": [3, 4]}, "sites": {"Miesto <i>": {"at": [5, 6], "label": "M<i>", "side": "left"}}}
        text = build.render(data, rentals, schools, places)
        self.assertIn('data-name="Hlavná" data-n="100" data-kids="10" data-seniors="25" data-k="0" data-s="2"', text)
        self.assertIn("Miesto &lt;i&gt;: od roku 2016 dokončených 100 bytov, povolených a nedokončených 70", text)
        self.assertIn("40 žiadostí zamietnutých", text)
        self.assertIn("Hlavná 2, cirkevná základná škola: 90 žiakov", text)
        self.assertIn('dodavatel/45715653/">A &amp; B</a>', text)
        self.assertIn("dokončených 40 z 100", text)
        self.assertIn("<td>neuvedené</td>", text)
        self.assertNotIn("Vzorová", text)
        self.assertIn("<strong>100 nových bytov</strong> v bytových domoch", text)
        self.assertIn("<strong>10 menej</strong>", text)
        self.assertIn("Dom &lt;b&gt;", text)
        self.assertNotIn("Dom <b>", text)


if __name__ == "__main__":
    unittest.main()
