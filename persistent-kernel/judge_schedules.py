"""The criteria of PROTOCOL5.md."""

import statistics

import acceptance as a
import learning as l


def judge(results):
    def values(f):
        return [f(r["schedules"]) for r in results]

    def bound(label, numbers, need, upper):
        low, high = l.interval(numbers)
        point = statistics.mean(numbers)
        if upper:
            outcome = a.verdict(high <= need, point <= need)
        else:
            outcome = a.verdict(low >= need, point >= need)
        print("%s: %.4f [%.4f, %.4f] need %s %s: %s" % (
            label, point, low, high, "<=" if upper else ">=", need, outcome))

    print()
    bound("1 errors, never over every",
          values(lambda s: s["never"]["errors"] / s["every"]["errors"]),
          1.03, True)
    bound("2 constructions, never over every",
          values(lambda s: s["never"]["built"] / s["every"]["built"]),
          0.35, True)
    bound("3a mean accuracy, hybrid-4 minus every",
          values(lambda s: s["hybrid-4"]["mean"] - s["every"]["mean"]),
          -0.005, False)
    bound("3b constructions, hybrid-4 over every",
          values(lambda s: s["hybrid-4"]["built"] / s["every"]["built"]),
          0.60, True)
    wins = sum(values(lambda s: min(
        s, key=lambda n: s[n]["built"] + 1000 * s[n]["errors"]) == "never"))
    print("4 never cheapest at 1000 per error: %d of %d streams, need 9: %s" % (
        wins, len(results), "pass" if wins >= 9 else "FAIL"))
    bound("5 final accuracy, rebuilt minus never",
          values(lambda s: s["every"]["final"] - s["never"]["final"]),
          0.01, False)
