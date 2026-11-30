# Noise-tolerant diagnosis, protocol

Written after "tolerant.py develop" and before "tolerant.py test".

## Development, already seen

Seeds 101 to 120, the samples of the first acceptance run, noise 0 and 0.1.
Minimum gains 2 to 5 were tried. The rule for choosing, fixed in the code before
the output was read, takes for each method the gain meeting the most point
estimate bounds (excess share and diagnostic miss), then the lowest mean excess.
It chose 5 for all three methods. For lookups, gains 3, 4 and 5 each met 13 of
16. None met the diagnostic miss bound for combined faults: with gain 5 it was
16.5 percent without noise and 19.4 percent with noise. A failure there on new
samples is therefore expected. For the spelling methods the new rule missed more
defects than the earlier rule, so both rules are reported for every method.

## Test

Seeds 201 to 220, 30 trials each, otherwise as in PROTOCOL.md: same corpus,
lexicon, faults, budget and retest order. Only the diagnosis differs. Noise 0
and 0.1 are judged; 0.2 is reported only.

## Rule

Items are the retests and the initial report, which is trusted. First take, among
the features of the report, those with the greatest (failures covered minus
passes covered), ties broken by the share of failures; remove the items they
cover. Repeat over features of the remaining failures while that difference is
at least 5. Failures left over stay unexplained. Suspects are the other words
having a chosen feature.

## Criteria for lookups, per condition and per judged noise level

1. Excess at most 1.5 in at least 90 percent of trials.
2. Mean diagnostic miss at most 5 percent (single faults) or 15 percent
   (combined).

Verdicts and intervals are as in PROTOCOL.md. Applying these bounds to noisy
verdicts is new; they were first adopted for error-free verdicts. Discovery
does not depend on the diagnosis rule and is reported without judgment. Computing
time is not retested.
