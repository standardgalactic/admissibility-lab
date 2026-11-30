"""What is lost if lookups that found nothing are not recorded?"""

import random
import statistics

import experiment as e
import kernel as k


def run(seed, trials=100, size=400, budget=40):
    rng = random.Random(seed)
    words = e.make_words(size, rng)
    print("seed", seed)
    for family in e.FAULTS:
        recall, with_all, without = [], [], []
        while len(recall) < trials:
            t = e.trial(words, family, rng)
            if t is None:
                continue
            queries, defects, reported, key = t
            rules = dict(e.TRUTH)
            if family == "wrong letter":
                rules[key[1]] = "?"
            else:
                del rules[key[1]]
            positive = [{(c, q) for c, q, a in
                         k.construct(w, e.environment(rules))[1]
                         if c == "rules" and a is not None} for w in words]
            recall.append(sum(key in positive[i] for i in defects)
                          / len(defects))
            for data, out in ((queries, with_all), (positive, without)):
                order = e.adaptive_order(
                    data, defects, reported, random.Random(len(recall)), budget)
                out.append(e.found(order, defects, reported, budget))
        print("  %-20s direct recall without absences %4.0f%% | adaptive "
              "with %3.0f%%, without %3.0f%%" % (
                  family, 100 * statistics.mean(recall),
                  100 * statistics.mean(with_all),
                  100 * statistics.mean(without)))


if __name__ == "__main__":
    for s in (1, 7, 11):
        run(s)
