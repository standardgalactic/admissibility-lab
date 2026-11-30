# Probing unexplained failures, protocol

Written after "probing.py develop" and before "probing.py test".

## Development, already seen

Seeds 101 to 120, noise 0 and 0.1. Probes per candidate of 3 and 5 were tried;
the same selection rule as in PROTOCOL2.md chose 5 for both methods. For
lookups the results for combined faults were, as mean diagnostic miss without
and with noise: old rule 11.0 and 13.6 percent, gain rule 13.6 and 17.8,
probing 14.0 and 15.6, all with 55 retests. So on development samples the old
rule at 55 retests missed least, probing was no better than the gain rule
without noise, and probing exceeded the 15 percent bound with noise.

## Test

Seeds 301 to 320, 30 trials each, corpus, faults and retest order as before.
Every rule uses at most 55 retests: "old" and "gain" take 55 from the retest
order; probing takes the first 40 and up to 15 probes. Noise 0 and 0.1 are
judged; 0.2 is reported only. Noise is fixed per word, as before.

## Probing rule

Start from the gain rule (minimum gain 5) on the first 40 retests and the
report. While at least 5 probes remain: among items seen and not covered by a
chosen feature, consider each feature of an observed failure that has at least 5
untested, uncovered carriers and has not been rejected. Take the one with the
greatest (failures minus passes), then share of failures, then fewest carriers,
remaining ties at random. Retest 5 of its carriers drawn at random. Accept the
feature if more than half fail; otherwise reject it. Suspects are the other
words having a chosen or accepted feature.

## Criteria for probing with lookups, per condition and judged noise level

1. Excess at most 1.5 in at least 90 percent of trials.
2. Mean diagnostic miss at most 5 percent (single) or 15 percent (combined).
3. Mean diagnostic miss lower than the gain rule at the same total budget. Pass
   if the upper end of the paired interval is below zero; inconclusive if only
   the point estimate is below zero; otherwise fail.

The difference from the old rule is reported without judgment. Intervals as in
PROTOCOL.md.
