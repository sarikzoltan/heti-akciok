# -*- coding: utf-8 -*-
"""A figyelő (scripts/watch.py) tesztjei. Futtatás: python -m unittest discover -s tests -v"""
import json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import watch as w  # noqa: E402

CASES = json.load(open(os.path.join(HERE, "watch_cases.json"), encoding="utf-8"))
ITEMS = CASES["items"]


def rule_of(r):
    return w.make_rule(r.get("term"), r.get("max"), r.get("minpct"), r.get("stores", []), r.get("excl", []))


def issue(n, title, body="", login="sarikzoltan", state="open"):
    return {"number": n, "title": title, "body": body, "user": {"login": login}, "state": state}


class SharedCases(unittest.TestCase):
    def test_cases(self):
        for c in CASES["cases"]:
            with self.subTest(c["name"]):
                got = {d["n"] for d in w.matches(rule_of(c["rule"]), ITEMS)}
                self.assertEqual(got, set(c["expect"]))


class Parsing(unittest.TestCase):
    def test_shared_issue_cases(self):
        for c in CASES["issues"]:
            with self.subTest(c["title"]):
                self.assertEqual(w.parse(issue(1, c["title"], c["body"])), c["expect"])

    def test_title_and_legacy_lines(self):
        r = w.parse(issue(1, "Figyelés: szemes kávé", "max ár: 3 000 Ft\nboltok: Lidl, aldi; Penny\nkizár: kapszula, \"instant kávé\"\nmin kedvezmény: 25%"))
        self.assertEqual(r["term"], "szemes kávé")
        self.assertEqual(r["alts"], [{"w": ["szemes", "kave"], "ph": []}])
        self.assertEqual((r["max"], r["minpct"]), (3000, 25))
        self.assertEqual(r["stores"], ["aldi", "lidl", "penny"])
        self.assertEqual(r["excl"], ["kapszula", "instant kave"])

    def test_issue_form_body(self):
        body = ("### Max ár (Ft)\n\n2500\n\n### Min. kedvezmény (%)\n\n_No response_\n\n"
                "### Boltok\n\nrossmann, dm, müller\n\n### Kizárt szavak\n\nbaba, \"utántöltő\"")
        r = w.parse(issue(2, "figyeles: Lenor | Silan", body))
        self.assertEqual(r["max"], 2500)
        self.assertIsNone(r["minpct"])
        self.assertEqual(r["stores"], ["dm", "muller", "ross"])
        self.assertEqual(r["excl"], ["baba", "utantolto"])
        self.assertEqual(len(r["alts"]), 2)

    def test_empty_form(self):
        body = "### Max ár (Ft)\n\n_No response_\n\n### Boltok\n\n_No response_"
        r = w.parse(issue(3, "Figyelés: tej", body))
        self.assertEqual((r["max"], r["minpct"], r["stores"], r["excl"]), (None, None, [], []))

    def test_unknown_store_ignored(self):
        r = w.parse(issue(4, "Figyelés: tej", "boltok: lidl, valami"))
        self.assertEqual(r["stores"], ["lidl"])

    def test_is_watch(self):
        self.assertTrue(w.is_watch(issue(1, "Figyelés: tej")))
        self.assertFalse(w.is_watch(issue(1, "Figyelés: tej", login="valaki")))
        self.assertFalse(w.is_watch(issue(1, "Hiba az oldalon")))
        self.assertFalse(w.is_watch(issue(1, "Figyelés: tej", state="closed")))
        self.assertFalse(w.is_watch(dict(issue(1, "Figyelés: tej"), pull_request={})))


class Flow(unittest.TestCase):
    """A teljes menet GitHub nélkül: visszaigazolás, majd napi új / olcsóbb találatok."""

    def setUp(self):
        self.comments = {}

    def history(self, n):
        seen, bot = set(), False
        for body in self.comments.get(n, []):
            bot = True
            for m in w.MARK.finditer(body):
                seen.update(json.loads(m[1]))
        return seen, bot

    def post(self, n, body):
        self.comments.setdefault(n, []).append(body)

    def test_confirm_then_daily(self):
        iss = [issue(7, "Figyelés: kávé", "kizár: instant")]
        sent = w.run(ITEMS, iss, self.history, self.post, event_issue=7)
        self.assertEqual(len(sent), 1)
        self.assertIn("A figyelés be van állítva", sent[0][1])
        self.assertIn("4 találat", sent[0][1])
        # másnap ugyanazok az ajánlatok: nincs új hozzászólás
        self.assertEqual(w.run(ITEMS, iss, self.history, self.post), [])
        # új termék + olcsóbb lett + új akciós időszak
        items2 = [dict(d) for d in ITEMS]
        items2[0]["p"] = 5499                       # Lavazza olcsóbb
        items2[2]["vf"] = "2026-12-22"              # Jacobs új időszak
        items2.append({"s": "spar", "n": "Douwe Egberts Omnia őrölt kávé", "q": "250 g", "p": 1299})
        sent = w.run(items2, iss, self.history, self.post)
        self.assertEqual(len(sent), 1)
        txt = sent[0][1]
        self.assertIn("3 új akciós találat", txt)
        self.assertIn("ebből 1 olcsóbb lett", txt)
        self.assertIn("korábban 5\u00a0999\u00a0Ft", txt)
        self.assertIn("Douwe Egberts", txt)
        self.assertNotIn("Tchibo", txt)
        # harmadnap: semmi új
        self.assertEqual(w.run(items2, iss, self.history, self.post), [])

    def test_no_match_confirmation_and_later_hit(self):
        iss = [issue(8, "Figyelés: pisztácia")]
        sent = w.run(ITEMS, iss, self.history, self.post, event_issue=8)
        self.assertIn("Most nincs találat", sent[0][1])
        items2 = ITEMS + [{"s": "lidl", "n": "Pisztácia sózott", "q": "200 g", "p": 1999, "o": 2499}]
        sent = w.run(items2, iss, self.history, self.post)
        self.assertIn("1 új akciós találat", sent[0][1])
        self.assertIn("Pisztácia sózott", sent[0][1])

    def test_old_issue_without_bot_comment_gets_confirmation(self):
        sent = w.run(ITEMS, [issue(9, "Figyelés: lenor")], self.history, self.post)
        self.assertIn("A figyelés be van állítva", sent[0][1])

    def test_edit_reconfirms(self):
        iss = issue(10, "Figyelés: kávé")
        w.run(ITEMS, [iss], self.history, self.post, event_issue=10)
        iss["body"] = "max ár: 2000"
        sent = w.run(ITEMS, [iss], self.history, self.post, event_issue=10)
        self.assertIn("legfeljebb 2\u00a0000\u00a0Ft", sent[0][1])
        self.assertIn("2 találat", sent[0][1])

    def test_event_only_touches_its_issue_and_skips_others(self):
        iss = [issue(11, "Figyelés: tej"), issue(12, "Figyelés: kávé"), issue(13, "Figyelés: kávé", login="idegen")]
        sent = w.run(ITEMS, iss, self.history, self.post, event_issue=12)
        self.assertEqual([n for n, _ in sent], [12])
        sent = w.run(ITEMS, iss, self.history, self.post)
        self.assertEqual(sorted(n for n, _ in sent), [11])  # a 12-es már kapott visszaigazolást, a 13-as idegen

    def test_row_formats(self):
        self.assertIn("**−20%**", w.row({"s": "muller", "n": "20% kedvezmény minden LENOR öblítőre", "deal": True, "vt": "2026-12-20"}))
        r = w.row({"s": "aldi", "n": "A|B", "q": "1 l", "p": 549, "o": 749, "next": True, "vf": "2026-12-22", "vt": "2026-12-28"})
        self.assertIn("A/B (1 l)", r)
        self.assertIn("**később:** 12.22.–12.28.", r)
        self.assertIn("(−27%)", r)

    def test_long_list_is_capped(self):
        many = [{"s": "lidl", "n": f"Kávé {i}", "q": "", "p": 1000 + i} for i in range(40)]
        txt, keys = w.compose(w.make_rule("kávé"), w.matches(w.make_rule("kávé"), many), set(), "confirm")
        self.assertEqual(len(keys), 40)
        self.assertIn("és még 15 további", txt)
        self.assertEqual(txt.count("\n| Lidl |"), 25)

    def test_marker_roundtrip_with_special_chars(self):
        d = {"s": "dm", "n": 'Termék "idézőjel" --> és ]', "q": "1 db", "p": 100}
        txt, _ = w.compose(w.make_rule("termék"), [d], set(), "confirm")
        seen = set()
        for m in w.MARK.finditer(txt):
            seen.update(json.loads(m[1]))
        self.assertIn(w.key(d), seen)


if __name__ == "__main__":
    unittest.main()
