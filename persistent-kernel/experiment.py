"""Targeted against random retesting on synthetic words with injected faults.

The words, spellings, and sounds are generated. Results say nothing about
real pronunciation. Standard library only; fixed seeds make runs repeatable.
"""

import math
import random
import statistics

import kernel as k

ONSETS = ["b", "d", "f", "g", "k", "l", "m", "n", "p", "r", "s", "t",
          "ph", "sh", "th", "ch", "gr", "pl", ""]
VOWELS = ["a", "e", "i", "o", "u", "ee", "oa", "ai"]
CODAS = ["", "", "n", "t", "l", "ng", "ck", "p", "h", "e"]

TRUTH = {x: x.upper() for x in "abdefghiklmnoprstuc"}
TRUTH.update({"ph": "F", "sh": "SH", "th": "TH", "ch": "CH", "ee": "IY",
              "oa": "OW", "ai": "EY", "ng": "NX", "ck": "K", "e$": ""})

FAULTS = {
    "missing pair": ["ph", "sh", "th", "ch", "ee", "oa", "ai", "ng", "ck"],
    "missing final rule": ["e$"],
    "wrong letter": list("abdfgiklmnoprstu"),
}


def make_words(count, rng):
    words = set()
    while len(words) < count:
        words.add("".join(
            rng.choice(ONSETS) + rng.choice(VOWELS) + rng.choice(CODAS)
            for _ in range(rng.choice([1, 2, 2]))))
    return sorted(words)


def environment(rules):
    return {"rules": rules, "voice": {"format": "{}"}}


def trial(words, family, rng):
    """Inject one fault; return None if it changes fewer than two words."""
    key = rng.choice(FAULTS[family])
    faulty = dict(TRUTH)
    if family == "wrong letter":
        faulty[key] = "?"
    else:
        del faulty[key]
    built = [k.construct(w, environment(faulty)) for w in words]
    defects = {i for i, w in enumerate(words)
               if built[i][0] != k.construct(w, environment(TRUTH))[0]}
    if len(defects) < 2:
        return None
    queries = [{(c, q) for c, q, _ in used if c == "rules"}
               for _, used in built]
    return queries, defects, rng.choice(sorted(defects)), ("rules", key)


def random_order(queries, defects, reported, rng):
    rest = [i for i in range(len(queries)) if i != reported]
    rng.shuffle(rest)
    return rest


def adaptive_order(queries, defects, reported, rng, budget):
    """Spectrum-based ranking (Ochiai score), updated after every test.

    It sees recorded queries and past verdicts, never the injected fault.
    """
    failed = {q: 1 for q in queries[reported]}
    passed = {}
    failures = 1
    rest = [i for i in range(len(queries)) if i != reported]
    rng.shuffle(rest)  # random tie breaking
    order = []
    while rest and len(order) < budget:
        score = {q: n / math.sqrt(failures * (n + passed.get(q, 0)))
                 for q, n in failed.items()}

        def rank(i):
            values = [score.get(q, 0.0) for q in queries[i]]
            return max(values), math.fsum(values) / len(values)

        best = max(rest, key=rank)
        rest.remove(best)
        order.append(best)
        table = failed if best in defects else passed
        failures += best in defects
        for q in queries[best]:
            table[q] = table.get(q, 0) + 1
    return order


def found(order, defects, reported, budget):
    """Fraction of the other defects found within the budget."""
    return len(set(order[:budget]) & defects) / (len(defects) - 1)


def compare(size=400, budget=40, trials=100, seed=1):
    rng = random.Random(seed)
    words = make_words(size, rng)
    print("%d words, %d tests per fault, %d trials per family" %
          (size, budget, trials))
    print("%-20s %7s %7s %9s %12s" %
          ("fault family", "defects", "random", "adaptive", "diagnosed S"))
    for family in FAULTS:
        rows = []
        while len(rows) < trials:
            t = trial(words, family, rng)
            if t is None:
                continue
            queries, defects, reported, key = t
            base = random_order(queries, defects, reported, rng)
            smart = adaptive_order(queries, defects, reported, rng, budget)
            suspects = {i for i, q in enumerate(queries) if key in q}
            assert defects <= suspects  # guaranteed by recorded absence
            rows.append((len(defects),
                         found(base, defects, reported, budget),
                         found(smart, defects, reported, budget),
                         len(suspects)))
        means = [statistics.mean(column) for column in zip(*rows)]
        print("%-20s %7.1f %6.0f%% %8.0f%% %12.1f" %
              (family, means[0], 100 * means[1], 100 * means[2], means[3]))


def scaling(sizes=(200, 400, 800, 1600, 3200), trials=40, seed=2):
    """How the correctly diagnosed suspect set grows with the corpus."""
    print("\nGrowth of suspects and true defects (missing pair)")
    print("%6s %9s %9s %6s" % ("N", "suspects", "defects", "B"))
    points = []
    for size in sizes:
        rng = random.Random(seed)
        words = make_words(size, rng)
        s, d = [], []
        while len(s) < trials:
            t = trial(words, "missing pair", rng)
            if t:
                queries, defects, _, key = t
                s.append(sum(key in q for q in queries))
                d.append(len(defects))
        points.append((math.log(size), math.log(statistics.median(s))))
        print("%6d %9.0f %9.0f %6.2f" % (
            size, statistics.median(s), statistics.median(d),
            statistics.median(s) / size))
    xs, ys = zip(*points)
    print("fitted exponent beta = %.2f" %
          statistics.linear_regression(xs, ys).slope)


if __name__ == "__main__":
    compare()
    compare(budget=100)
    scaling()
