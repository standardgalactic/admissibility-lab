# Learning from corrections, protocol

Written after "learning.py develop" and before "learning.py test".

## Disclosure

The five numerical bounds were written into learning.py after one small trial
run (seed 400, 1000 stream words, minimum support 4) and before the development
streams; they were not changed afterwards. On development seeds 401 to 403, with
the chosen support of 2, the incremental learner ended 1.6 points below the
periodic rebuild in mean reserved accuracy, so criterion 2 is expected to fail.
The other criteria were met on those streams.

## Data

Candidate words as in PROTOCOL.md. Each stream draws 4000 stream words and 4000
reserved words, disjoint, uniformly. Related forms of a word may fall on both
sides. Stream words arrive in 8 batches of 500, each with its listed
pronunciations; the first in sorted order is the correction used for induction.
Reserved words never inform any rule.

## Systems

memorizer: the starting rules plus an exception for every known word they miss.
incremental: keeps its rules from batch to batch. After each batch it proposes
rules (a spelling key already consulted by some exception, with the sounds that
would repair that word), tries them in order of support, and keeps a rule if it
lowers the combined length of rules and exceptions and repairs on balance at
least 2 known words. Only words that consulted the key are rebuilt.
rebuild: after each batch, the same procedure from the starting rules on all
words seen so far.

## Measures

Share of reserved words pronounced acceptably by the rules alone; exceptions
needed for known words; errors on each batch before it is learned; reserved
words won and lost between batches; constructions executed (cumulative for
rebuild over all batches); processor time; combined description length.

## Criteria, at the end of the stream, over seeds 411 to 420

1. Reserved accuracy, incremental minus memorizer: at least 5 points.
2. Reserved accuracy, incremental minus rebuild: at least -1 point.
3. Exceptions, incremental over memorizer: at most 0.90.
4. Errors on the last batch, incremental over memorizer: at most 0.90.
5. Constructions executed, incremental over rebuild: at most 0.50.
6. In every stream, the incremental learner's recorded errors and consulted keys
   equal those of a full replay.

For 1 to 5: pass if the unfavourable end of a 95 percent bootstrap interval over
streams satisfies the bound; inconclusive if only the mean does; otherwise fail.
