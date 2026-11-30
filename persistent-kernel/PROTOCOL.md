# Acceptance experiment, protocol

Written before acceptance.py was run. The targets were chosen after the earlier
English results were known, and the fault families are the same, so this is a
check on fresh samples and a changed corpus, not an independent replication.

## Corpus and system

All candidate words of the earlier prototype (regular and irregular). The intact
system consults an exception lexicon by whole word, then the spelling rules.
Every word that the rules get wrong has a lexicon entry holding one listed
pronunciation. Each sample is 1600 words drawn uniformly from the candidates.
Rule faults cannot change a word answered by the lexicon. No rules are induced,
so no induction or held-out split is needed here.

## Faults and sampling

Conditions: multi-letter rule removed; word-final rule removed; single-letter
rule replaced by "?"; one multi-letter removal plus one letter replacement.
Keys are uniform within a family. Trials with fewer than 3 defective words are
redrawn. Per condition: 20 samples (seeds 101 to 120), 30 trials each.
The initial report is uniform among defective words and is excluded from all
measures. Budget 40. Verdicts are error free for every judged criterion. A
second pass with one verdict in ten reversed is reported and not judged.

## Methods

traces: all recorded lookups, including empty ones and the lexicon lookup.
spelling: letter 1, 2 and 3-grams with an end marker.
spelling-lex: the same, with words that have a lexicon entry given no features
(membership can be read from the lexicon without recording anything).
exhaustive: rebuild and check every other word.

Retest order: the earlier adaptive Ochiai order, unchanged.
Diagnosis after the 40 retests: score every feature of every observed failure;
take all features tied at the top score; remove the failures they cover; repeat
on the remaining failures until none remain. Scores use the remaining failures
and all observed passes. Suspects are the other words having a chosen feature.

## Measures

D: other defective words. S: other suspects. R: defective words among retests.
excess = |S| / |D|. diagnostic miss = |D - S| / |D|.
recall = |R| / |D|. ceiling = min(1, 40 / |D|).

## Criteria, judged separately for each condition, for traces

Each verdict is pass, inconclusive or fail. Intervals are 95 percent, from a
bootstrap that resamples whole samples (2000 repeats, seed 0).

1. Excess at most 1.5 in at least 90 percent of trials. Pass if the lower end of
   the interval for that share is at least 0.90; inconclusive if only the point
   estimate is; otherwise fail.
2. Mean diagnostic miss at most 5 percent (single faults) or 15 percent
   (combined). Pass if the upper end is within the bound; inconclusive if only
   the point estimate is; otherwise fail.
3. Discovery, against whichever of spelling and spelling-lex has the higher mean
   recall. If that baseline is at least 10 points below the mean ceiling, traces
   must exceed it by 5 points (pass: lower end of the paired difference at least
   +5). Otherwise traces must be no more than 2 points below it (pass: lower end
   at least -2). Inconclusive if only the point estimate qualifies.
4. Total CPU time over 30 episodes on one sample, including recording and index
   construction, ordering, diagnosis and rebuilding of suspects, lower than for
   each baseline that also meets criterion 2. Exhaustive retesting always meets
   it. Timed in a single process, median of 5 repeats on seed 101. Repair is
   identical across methods and is omitted. If it fails, report verdicts saved
   and the price per verdict (in CPU seconds) at which traces would break even
   with exhaustive retesting.

No criterion, parameter or method is changed after results are seen. Any
correction of a programming error is listed with the results.
