# The culpa score: method, attribution, and development history

## 1. Problem statement

Given an ordered stream of records partitioned into independent sequences,
and a set of declared window invariants, some small number of records have
been corrupted. Violations are observable; corruptions are not. Produce a
ranking of records by likelihood of corruption, with evidence.

This is *localization*, not detection (the invariants already detect) and
not repair (we propose, never apply). The practical gap it fills:
assertion frameworks (Great Expectations, deequ) stop at detection; a
failed pairwise check implicates every record in its scope, and on our
benchmarks that over-flags by roughly 2x.

## 2. The method

**Stage 1 — conflict hypergraph.** Evaluate every invariant window;
failures become hyperedges over the records they read. Records touching
no violation are exonerated (given the declared invariants).

**Stage 2 — coverage.** Candidate score seed: sum over incident
violations of 1/|scope|. Selecting max-coverage records greedily and
discharging their violations is the classical greedy hitting-set
heuristic; in database-repair theory, (subset-)minimal repairs correspond
to minimal hitting sets of the conflict hypergraph. Coverage alone cannot
distinguish the two records of a single violating pair — that tie is
structural.

**Stage 3 — counterfactual corroboration (the contribution).** Each
violating window proposes *repair stories* for each record in its scope:
the single-record edits that would satisfy that window (a broken running
total proposes fixing the total *or* the delta). For candidate record r
and story x:

1. hypothetically patch r with x;
2. re-check **every** window touching r — violating and currently
   satisfied alike, across all invariants;
3. the story's corroboration = fraction of those windows that pass.

A record's corroboration is its best story's ratio. The final score is
`coverage x (0.25 + 0.75 x corroboration)`; ties prefer stories touching
fewer fields (Fellegi-Holt minimal change), then stream order. Greedy
selection repeats until violations are exhausted; the ranking is completed
with the remaining implicated records by initial score.

**Why the counterfactual works.** If r is the sole corrupt record in its
neighborhood, the true pre-corruption value is a story some window
proposes, and under it *all* of r's windows pass: corroboration 1. If r is
innocent but adjacent to the culprit, any edit to r that pacifies the
violating window contradicts the clean windows r shares with its other
neighbors: corroboration < 1. The signal is exactly the asymmetry between
"fixing you fixes everything" and "fixing you breaks something else."

Complexity: with v violations, s = max scope, t = windows touching a
record, k stories per violation — each greedy round scores O(v·s)
candidates at O(k·t) checks each; with well-separated corruptions this is
linear in violations and independent of stream length after the single
evaluation pass.

## 3. What is borrowed, what is new

Borrowed, with citations:

- **Conflict hypergraphs; repairs as minimal hitting sets / vertex
  covers** — database repair literature around denial constraints
  (e.g. Rekatsinas et al., *HoloClean*, VLDB 2017; work on diversified
  repairs of denial-constraint violations; Bertossi's line connecting
  repairs to model-based diagnosis).
- **Minimal-change error localization** — Fellegi & Holt (JASA 1976):
  find the fewest *fields* of one record to change so it passes all
  edits. NP-hard in general.
- **Greedy set-cover/hitting-set approximation** — folklore.

New, to our knowledge (checked July 2026; closest work reviewed below):

1. **The counterfactual corroboration test** — scoring candidates by
   whether their proposed repairs preserve currently-*satisfied* windows.
   Repair-based reasoning exists in cleaning systems, but as a repair
   objective, not as a localization score resolving scope ambiguity.
2. **The sequence-invariant framing** — chain invariants with sliding
   scopes as the constraint class, where overlapping windows make the
   counterfactual informative. Denial-constraint work is
   relational-pairwise; sequence structure is what gives each record
   multiple corroborating windows.
3. **The localization benchmark** — seeded corruption injection into
   clean (real and synthetic) streams with AP/effort metrics against
   assertion-tool, count-ranking, and outlier-detection baselines. VERSA
   (arXiv:2601.21981) is the nearest neighbor on sports event data and is
   a format + rule-based auto-correction — no ranking, no localization
   metrics.

## 4. The development history, honestly

The first version of stage 3 used *modal voting*: collect proposals and
score agreement, without re-checking satisfied windows. **It lost to the
count-rank baseline** (AP 0.43 vs 0.79 on ledgers): for a single violating
pair, both records propose self-consistent repairs and voting cannot
separate them; greedy then picks one essentially at random, and the
truncated ranking missed swap partners entirely (effort = 100%).

The failure analysis — visible in the git history — produced the two
fixes that define the method: richer multi-story proposals, and
corroboration against satisfied windows. Post-fix AP: 0.92-0.99 across
datasets. We keep this section because the benchmark-first discipline is
the point: the same harness that exposed the bad version certifies the
good one, and `tests/test_benchmark.py` pins the superiority so a
regression fails CI, not the reader.

## 5. Limitations

- **Declared invariants only.** Corruption invisible to every invariant
  is invisible to culpa (e.g. a plausible-but-wrong `n_events` field
  no invariant reads). Localization quality is bounded by invariant
  coverage of the schema.
- **Well-separated corruptions.** The benchmark spaces corruptions >3
  records apart. Adjacent corruptions can entangle each other's
  counterfactuals; the greedy loop still discharges them in sequence but
  we have not characterized the degradation.
- **Insertions and deletions** are out of scope for v1: a dropped row
  isn't there to rank, and identical duplicates are interchangeable,
  making ground truth ill-defined. Both are natural extensions (gap
  records; equivalence-class truth sets).
- **Proposal quality is invariant-dependent.** Invariants without solvers
  (e.g. `monotone`) contribute coverage but no corroboration; a stream
  guarded only by such invariants degrades gracefully toward count-rank
  behavior.
- **Adversarial corruption** consistent with all invariants (e.g. a
  swapped winner *and* consistently adjusted scores) defeats any
  invariant-based method by construction.

## 6. References

- I. Fellegi & D. Holt (1976). *A systematic approach to automatic edit
  and imputation.* JASA 71(353).
- T. Rekatsinas, X. Chu, I. Ilyas, C. Ré (2017). *HoloClean: Holistic
  Data Repairs with Probabilistic Inference.* VLDB.
- L. Bertossi (2015+). *From causes for database queries to repairs and
  model-based diagnosis and back.* (arXiv:1507.00257)
- Work on diversified minimal repairs of denial-constraint violations
  (Information Systems, 2022).
- VERSA: *Verified Event Data Format for Reliable Soccer Analytics*
  (arXiv:2601.21981).
