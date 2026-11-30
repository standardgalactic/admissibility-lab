"""Fault localization on real English words from the CMU Pronouncing Dictionary.

Needs: pip install cmudict==1.1.3 wordfreq==3.1.1
Words are kept only if the hand-written rules already reproduce one listed
pronunciation (stress removed). This selects an easy, regular fragment of
English; faults are then injected into the rules. Exploratory: no thresholds
were fixed in advance.
"""

import math
import random
import re
import statistics

import cmudict
from wordfreq import top_n_list

import experiment as e

RULES = {
    "a": "AE", "b": "B", "c": "K", "d": "D", "e": "EH", "f": "F", "g": "G",
    "h": "HH", "i": "IH", "j": "JH", "k": "K", "l": "L", "m": "M", "n": "N",
    "o": "AA", "p": "P", "r": "R", "s": "S", "t": "T", "u": "AH", "v": "V",
    "w": "W", "x": "K S", "y": "Y", "z": "Z",
    "bb": "B", "dd": "D", "ff": "F", "gg": "G", "ll": "L", "mm": "M",
    "nn": "N", "pp": "P", "rr": "R", "ss": "S", "tt": "T", "zz": "Z",
    "sh": "SH", "ch": "CH", "th": "TH", "ph": "F", "ck": "K", "ng": "NG",
    "nk": "NG K", "wh": "W", "qu": "K W", "tch": "CH", "dge": "JH",
    "ee": "IY", "ea": "IY", "oa": "OW", "ai": "EY", "ay": "EY", "oy": "OY",
    "oi": "OY", "ou": "AW", "ow": "OW", "oo": "UW", "aw": "AO", "au": "AO",
    "ar": "AA R", "or": "AO R", "er": "ER", "ir": "ER", "ur": "ER",
    "igh": "AY",
    "y$": "IY", "e$": "", "le$": "AH L", "ey$": "IY", "s$": "Z",
}


def construct(word, rules):
    """Longest spelling first; every lookup is recorded, found or not."""
    queries, sounds, i = [], [], 0

    def ask(key):
        queries.append((key, rules.get(key)))
        return rules.get(key)

    while i < len(word):
        for size in (3, 2, 1):
            piece = word[i:i + size]
            if len(piece) < size:
                continue
            sound = ask(piece + "$") if i + size == len(word) else None
            if sound is None:
                sound = ask(piece)
            if sound is not None:
                sounds.append(sound)
                i += size
                break
        else:
            sounds.append("?")
            i += 1
    return " ".join(s for s in sounds if s), queries


def corpus():
    """Common words the correct rules get right, and the share they represent."""
    listed = cmudict.dict()
    candidates = [w for w in top_n_list("en", 60000)
                  if re.fullmatch("[a-z]{3,10}", w) and w in listed]
    good = []
    for w in candidates:
        variants = {" ".join(p.rstrip("012") for p in v) for v in listed[w]}
        if construct(w, RULES)[0] in variants:
            good.append((w, variants))
    return good, len(candidates)


def spelling(word):
    """Features available without any provenance: letter 1-, 2- and 3-grams."""
    padded = word + "$"
    return {padded[i:i + n] for n in (1, 2, 3)
            for i in range(len(padded) - n + 1)}


def pick_fault(family, rng):
    if family == "missing multi-letter":
        return rng.choice([k for k in RULES if len(k) > 1 and "$" not in k])
    if family == "missing word-final":
        return rng.choice([k for k in RULES if "$" in k])
    return rng.choice([k for k in RULES if len(k) == 1])


def trial(words, families, rng):
    """Inject one fault per listed family. None if fewer than 3 defects."""
    faulty, keys = dict(RULES), []
    for family in families:
        key = pick_fault(family, rng)
        while key in keys:
            key = pick_fault(family, rng)
        keys.append(key)
        if family == "wrong letter":
            faulty[key] = "?"
        else:
            del faulty[key]
    built = [construct(w, faulty) for w, _ in words]
    defects = {i for i, (_, ok) in enumerate(words) if built[i][0] not in ok}
    if len(defects) < 3:
        return None
    full = [{k for k, _ in q} for _, q in built]
    found_only = [{k for k, a in q if a is not None} for _, q in built]
    return full, found_only, defects, rng.choice(sorted(defects)), keys


def order(features, defects, reported, seed, budget, noise):
    """Adaptive ranking; each verdict it sees is flipped with chance noise."""
    rng = random.Random(seed)
    flips = {i for i in range(len(features)) if rng.random() < noise}
    flips.discard(reported)
    return e.adaptive_order(features, defects ^ flips, reported, rng, budget)


def diagnose(features, defects, tested, reported):
    """Name the top-scoring features after testing; return rho and miss rate."""
    failed = [i for i in tested if i in defects] + [reported]
    passed = [i for i in tested if i not in defects]
    candidates = set(features[reported])

    def score(k):
        f = sum(k in features[i] for i in failed)
        n = f + sum(k in features[i] for i in passed)
        return f / math.sqrt(len(failed) * n)

    scores = {k: score(k) for k in candidates}
    best = max(scores.values())
    top = {k for k, v in scores.items() if v >= best - 1e-12}
    suspects = {i for i, f in enumerate(features) if f & top}
    return (len(suspects) / len(defects),
            len(defects - suspects) / len(defects))


def diagnosis(words, seed=1, trials=300, size=400, budget=40):
    """Diagnosis from verdicts alone, without being told the faulty key."""
    print("\nafter 40 error-free retests, suspects named from the top score")
    print("%-22s %-9s %10s %9s %11s" % (
        "family", "features", "median rho", "mean rho", "mean missed"))
    for family in ["missing multi-letter", "missing word-final",
                   "wrong letter"]:
        rng = random.Random(seed)
        sample = rng.sample(words, size)
        grams = [spelling(w) for w, _ in sample]
        results = {"spelling": [], "queries": []}
        while len(results["queries"]) < trials:
            t = trial(sample, [family], rng)
            if t is None:
                continue
            full, _, defects, reported, _ = t
            s = rng.randrange(10 ** 9)
            for name, features in (("spelling", grams), ("queries", full)):
                ranking = order(features, defects, reported, s, budget, 0.0)
                results[name].append(
                    diagnose(features, defects, ranking[:budget], reported))
        for name, rows in results.items():
            rho, missed = zip(*rows)
            print("%-22s %-9s %10.2f %9.2f %10.1f%%" % (
                family, name, statistics.median(rho), statistics.mean(rho),
                100 * statistics.mean(missed)))


def compare(words, families, seed, trials=100, size=400, budget=40, noise=0.0):
    rng = random.Random(seed)
    sample = rng.sample(words, size)
    grams = [spelling(w) for w, _ in sample]
    rows = []
    while len(rows) < trials:
        t = trial(sample, families, rng)
        if t is None:
            continue
        full, found_only, defects, reported, _ = t
        s = rng.randrange(10 ** 9)
        row = [len(defects), min(1, budget / (len(defects) - 1))]
        base = e.random_order(full, defects, reported, random.Random(s))
        for ranking in (
                base,
                order(grams, defects, reported, s, budget, noise),
                order(found_only, defects, reported, s, budget, noise),
                order(full, defects, reported, s, budget, noise)):
            row.append(e.found(ranking, defects, reported, budget))
        rows.append(row)
    return rows


def interval(differences, seed=0, repeats=2000):
    """Percentile bootstrap 95% interval for a mean paired difference."""
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(differences, k=len(differences)))
                   for _ in range(repeats))
    return means[int(0.025 * repeats)], means[int(0.975 * repeats)]


def excess(words, sizes=(200, 400, 800, 1600), trials=200, seed=5):
    """Suspects per true defect when the faulty keys are supplied."""
    print("\nrho = suspects / defects, faulty key supplied (upper reference)")
    for size in sizes:
        if size > len(words):
            continue
        rng = random.Random(seed)
        sample = rng.sample(words, size)
        ratios, missed = [], 0
        while len(ratios) < trials:
            family = rng.choice(["missing multi-letter", "missing word-final",
                                 "wrong letter"])
            t = trial(sample, [family], rng)
            if t:
                full, _, defects, _, keys = t
                suspects = {i for i, q in enumerate(full) if q & set(keys)}
                missed += len(defects - suspects)
                ratios.append(len(suspects) / len(defects))
        ratios.sort()
        print("  N=%5d median %.2f  90th %.2f  max %.2f  missed %d" % (
            size, statistics.median(ratios), ratios[int(.9 * trials)],
            ratios[-1], missed))


def main():
    words, total = corpus()
    print("rules reproduce %d of %d candidate words (%.1f%%)" %
          (len(words), total, 100 * len(words) / total))
    families = ["missing multi-letter", "missing word-final", "wrong letter"]
    conditions = [([f], 0.0) for f in families]
    conditions += [([f], 0.1) for f in families]
    conditions.append((["missing multi-letter", "wrong letter"], 0.0))
    print("400 words, 40 retests, 100 faults x 3 seeds per condition")
    print("%-34s %5s %5s %6s %6s %6s %6s %6s  %s" % (
        "condition", "noise", "D", "rand", "spell", "no-abs", "full",
        "limit", "full minus spell (95%)"))
    for fams, noise in conditions:
        rows = [r for seed in (1, 2, 3)
                for r in compare(words, fams, seed, noise=noise)]
        d, m, a, b, c, f = (statistics.mean(col) for col in zip(*rows))
        low, high = interval([r[5] - r[3] for r in rows])
        print("%-34s %5.2f %5.1f %5.0f%% %5.0f%% %5.0f%% %5.0f%% %5.0f%%  "
              "[%+.1f, %+.1f]" % (
                  " + ".join(fams), noise, d, 100 * a, 100 * b, 100 * c,
                  100 * f, 100 * m, 100 * low, 100 * high))
    excess(words)
    diagnosis(words)


if __name__ == "__main__":
    main()
