"""The pronunciation trace. All words, sounds, and reports are invented."""

import kernel as k

RULES_1 = {"a": "AE", "e": "EH", "e$": "", "g": "G", "h": "HH", "i": "IH",
           "l": "L", "ll": "L", "n": "N", "o": "OW", "p": "P", "r": "R",
           "u": "AH"}


def show(history, title, numbers):
    print("\n" + title)
    for n in numbers:
        r = k.results(history)[n]
        s = k.status(history, n)
        print("  #%-3d %-7s %-22s accepted=%-5s review=%s" % (
            n, r["word"], r["output"], s["accepted"], s["review"]))


def run():
    h = k.History()
    k.set_component(h, "voice", {"format": "/{}/"})
    k.set_component(h, "lexicon", {"one": "W AH N"})
    k.set_component(h, "rules", RULES_1)

    first = {w: k.build(h, w) for w in ("phone", "graph", "one", "uphill")}
    k.expect(h, "one", "/W AH N/", "dictionary")
    k.expect(h, "uphill", "/AH P HH IH L/", "speaker A")
    k.test(h, first["one"])
    k.test(h, first["uphill"])
    show(h, "Initial results", first.values())

    review = k.report(h, first["phone"], "/F OW N/", "speaker B")
    before = h.event(review)["data"]["suspects"]
    show(h, "After the report (review only, support intact)", before)

    after = k.localize(
        h, review, [["rules", "ph"]],
        "no rule exists for the spelling ph", "maintainer")
    show(h, "After localization on an absence query", before)

    k.expect(h, "graph", "/G R AE F/", "speaker B")
    tests = {n: k.test(h, n) for n in after}
    show(h, "After retesting the narrowed set", before)

    k.set_component(h, "rules", dict(RULES_1, ph="F"))
    changed = k.stale(h)
    second = {k.results(h)[n]["word"]: k.build(h, k.results(h)[n]["word"])
              for n in changed}
    for n in second.values():
        k.test(h, n)
    show(h, "Rebuilt under rules version 2 (note the regression)",
         second.values())

    k.set_component(h, "lexicon",
                    {"one": "W AH N", "uphill": "AH P HH IH L"})
    repaired = k.build(h, "uphill")
    k.test(h, repaired)
    show(h, "After adding a lexicon exception", [repaired])

    total = len(first)
    print("\nSuspects before localization: %d of %d" % (len(before), total))
    print("Suspects after localization:  %d of %d (B = %.2f)" % (
        len(after), total, len(after) / total))
    print("Failed retests: %d, tests run in narrowed set: %d" % (
        sum(v == "fail" for v in tests.values()), len(tests)))
    return h


if __name__ == "__main__":
    run().save("history.jsonl")
