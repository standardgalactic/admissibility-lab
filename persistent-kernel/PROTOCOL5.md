# Rebuild schedules, protocol

Written after "schedules.py develop" and before "schedules.py test". The bounds
below were chosen after reading the development output, in which all were met.
They are predictions to be checked on new streams.

Streams, learner, minimum support and batches as in PROTOCOL4.md; seeds 421 to
430. Schedules: never rebuild; hybrid-R learns after each batch and rebuilds
from the history at every R-th batch (R = 2, 4, 8); every rebuilds at every
batch; wait-R does nothing between rebuilds (R = 2, 4, 8). Constructions are
those executed to maintain the library. Errors are arriving words pronounced
unacceptably by the library current when they arrive. Accuracy is on reserved
words, averaged over the 8 checkpoints (mean) or at the last (final).

1. Errors, never over every: at most 1.03.
2. Constructions, never over every: at most 0.35.
3. Hybrid-4 against every: (a) mean accuracy no more than 0.5 points lower;
   (b) constructions at most 0.60 of it.
4. With an error priced at 1000 constructions, never is the cheapest schedule
   in at least 9 of 10 streams.
5. Final accuracy, every minus never: at least 1 point.

For 1, 2, 3 and 5 the verdicts and bootstrap are as in PROTOCOL4.md.
