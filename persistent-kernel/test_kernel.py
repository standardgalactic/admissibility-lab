import contextlib
import io
import os
import random
import tempfile
import unittest

import demo
import kernel as k


class KernelTests(unittest.TestCase):
    def setUp(self):
        self.h = k.History()
        k.set_component(self.h, "voice", {"format": "/{}/"})
        k.set_component(self.h, "rules", dict(demo.RULES_1))
        self.r = k.build(self.h, "graph")

    def test_new_entry_makes_absence_dependent_result_stale(self):
        self.assertEqual(k.stale(self.h), [])
        k.set_component(self.h, "lexicon", {"graph": "G R AE F"})
        self.assertEqual(k.stale(self.h), [self.r])

    def test_unqueried_entry_does_not_make_result_stale(self):
        k.set_component(self.h, "lexicon", {"other": "X"})
        self.assertEqual(k.stale(self.h), [])

    def test_report_does_not_withdraw_support(self):
        k.expect(self.h, "graph", "/G R AE P HH/", "A")
        k.test(self.h, self.r)
        other = k.build(self.h, "gap")
        k.report(self.h, other, "/wrong/", "B")
        s = k.status(self.h, self.r)
        self.assertTrue(s["accepted"] and s["review"])

    def test_clearing_one_review_leaves_another_open(self):
        other = k.build(self.h, "gap")
        first = k.report(self.h, other, "/x/", "A")
        k.report(self.h, other, "/y/", "B")
        k.localize(self.h, first, [], "unrelated", "C")
        self.assertTrue(k.status(self.h, self.r)["review"])

    def test_retraction_removes_support_but_keeps_record(self):
        x = k.expect(self.h, "graph", "/G R AE P HH/", "A")
        k.test(self.h, self.r)
        self.assertTrue(k.status(self.h, self.r)["accepted"])
        k.retract(self.h, x, "mistaken")
        self.assertFalse(k.status(self.h, self.r)["accepted"])
        self.assertEqual(len(list(self.h.events("test"))), 1)

    def test_conflicting_evidence_is_unknown(self):
        k.expect(self.h, "graph", "/a/", "A")
        k.expect(self.h, "graph", "/b/", "B")
        self.assertEqual(k.test(self.h, self.r), "unknown")

    def test_unchanged_answers_give_unchanged_output(self):
        rng = random.Random(0)
        keys = list(demo.RULES_1) + ["ph", "gr", "ap", "h$"]
        words = ["graph", "phone", "uphill", "nine", "pal"]
        checked = 0
        for _ in range(3000):
            old = {"rules": {x: x for x in keys if rng.random() < 0.6},
                   "voice": {"format": "{}"}}
            new = {"rules": dict(old["rules"]), "voice": old["voice"]}
            key = rng.choice(keys)
            if new["rules"].pop(key, None) is None:
                new["rules"][key] = "Z"
            word = rng.choice(words)
            output, queries = k.construct(word, old)
            if all(new.get(c, {}).get(q) == a for c, q, a in queries):
                self.assertEqual(k.construct(word, new)[0], output)
                checked += 1
        self.assertGreater(checked, 100)

    def test_reload_gives_same_state_and_detects_alteration(self):
        with contextlib.redirect_stdout(io.StringIO()):
            h = demo.run()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "h.jsonl")
            h.save(path)
            again = k.History.load(path)
            self.assertEqual(list(h.events()), list(again.events()))
            for n in k.results(h):
                self.assertEqual(k.status(h, n), k.status(again, n))
            with open(path, encoding="utf-8") as f:
                text = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace("speaker B", "speaker C", 1))
            with self.assertRaises(ValueError):
                k.History.load(path)


if __name__ == "__main__":
    unittest.main()
