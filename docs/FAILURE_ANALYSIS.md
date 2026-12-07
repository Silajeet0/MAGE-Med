# Failure analysis — R8

## Historical zero strict correspondence

The original patient-only study remains under
`var/evaluation/research-live-final/`:111 observations,108 RUN,2 FAILED,
1 BLOCKED. Its two failed generations were hybrid/historical-condition and
vector/old-history. Chest-X-ray was blocked, not measured, and is excluded from
the reconciled two-modality core study. These records were not replaced.

Read-only audit loaded all13 saved schema-valid raw drafts, their original
selected evidence IDs and the original canonical SQLite catalog. Reapplying
the unchanged scorer reproduced **13/13** recorded strict groundedness,
citation-correctness and unsupported-proxy results. There were **21 claims /
53 citation links**:38 links did not resolve in the supplied canonical context;
the remaining15 links had a valid source ID but failed whole-excerpt matching.
One of those was a shorter verbatim subspan. Seven drafts both asserted claims
and declared abstention. Claimed abstention did not erase their assertions from
the scoring denominator.

The UUID parser correctly accepted syntactically valid strings, including
invented UUIDs. Source resolution then rejected invented IDs. This is a model
identity-grounding failure, not evidence that UUID syntax validation proves a
citation exists. Question-only drafts had no supplied chart/source IDs and
still invented cited patient assertions. Some source-backed drafts paraphrased
the note or question rather than copying the prompted whole quotation. Valid
source identity was therefore insufficient for strict correspondence.

The common research prompt explicitly requested complete supplied excerpts or
structured JSON, exact IDs, at most two claims and abstention when evidence was
absent. The research adapter validated JSON/schema but did not filter claims
before offline scoring. The verifier checked patient scope, source identity,
value/unit consistency and quotation correspondence against canonical sources.
Each citation link was tested separately; one valid link could not launder a
bad second link. No evaluation implementation bug was found explaining away the
historical zero result.

The matching requirement is intentionally restrictive. A paraphrase or shorter
correct quotation can fail it without being medically false. The historical
“unsupported” metric means **not exactly source-corresponding under that rule**,
not independently adjudicated medical hallucination. The saved outputs show a
combination of invented IDs, excerpt/format noncompliance, inconsistent
abstention and small-model limitations. No clinician adjudication or alternate
semantic score is available. The two failed calls have only their retained
failure categories; invalid provider bodies were not archived, so their precise
schema/truncation/content causes cannot be reconstructed or asserted.

Thirteen drafts are the conditional scoring set from15 attempted generations,
with successful-arm denominators5/4/4. Failed calls have undefined claim-quality
rates, not zeros or silent exclusions. The new study changes corpus/context,
candidate eligibility, seed, schema/prompt and output budget; it is not a paired
rescore or an independently comparable correction of that historical study.

## R8 metric correction and interrupted pilot

Code review found a new temporal metric defect: an “outdated observation” counter
also counted old notes and divided by all returned sources. Corrected
**ranked-source-2.0.1** counts outdated observations over returned observations;
all-source wrong-time and unknown-time counts remain separate. A regression with
one old note, one old observation and one current observation requires1/2 for
the observation metric and2/3 for wrong-time evidence. Zero observations gives
an undefined observation rate. This correction does not affect or explain the
historical strict-groundedness result.

The initial `r8-2.0.0-20261204` directory is retained with54 actual retrieval
observations, one saved patient-only raw-generation receipt and an interrupted
subsequent generation call. C had not run. Its `interruption.json` records the
failed/interrupted study, unavailable later experiments and unrun tracking.
Queries, labels, prompt, seed and retrieval settings were not optimized using
that pilot. The corrected study uses a separate directory/version; pilot runs
and held-out-question exposure limit any independence claim.

## Cold startup and scope of verification

Pre-evaluation twice reproduced a45s MLflow delivery timeout and8s fixture
shutdown failure; one following Alembic fixture then raised `KeyError: config`.
SDK/database initialization is now an explicit fixture prerequisite, leaving
the delivery assertions unchanged. The ordinary R6 command passed5 tests in
115.93s. The evaluation API separately records real SDK startup time. This does
not relabel the old failures or establish power-on-cold system performance.

Raw research generation, post-hoc verification and governed production packets
are distinct. The same saved B artifacts are checked again without regeneration.
Adversarial software labels provide detection ground truth; naturally generated
clinical interpretations do not. Rejecting or withholding unsupported output
does not prove that retained interpretations are clinically correct. Explicit
source validity, rejection, abstention, coverage and indeterminate findings must
remain visible alongside successful execution.

## Measured R8 failures and diagnostic correction

All302 experimental observations executed; that does not make their outputs
correct. Actual negative findings include weaker graph/hybrid retrieval than
vectors under these labels, missed reference definitions in graph expansion,
eleven wrong-time sources without filtering, and zero strict-supported raw
claims in all six B drafts. Ten claims contained14 citation links: five valid
patient IDs and nine prose/key strings used as identifiers. None had exact
source support. Four drafts simultaneously asserted claims and abstention;
all four reference-augmented drafts labeled their claims as patient evidence.
These are observed citation/schema-semantic/attribution and model failures,
not an argument to discard the metric. Actual schema validation alone passed6/6.

Matched verification rejected all ten B claims, leaving accepted coverage0.
Two governed production workflows instead reached review with source integrity
passed and one indeterminate mixed claim each. They use their own established
production prompt/schema/governance, so they are not a causal before/after
comparison with B. Filtering/source correspondence does not adjudicate medical
entailment or patient applicability. The explicit warm test approval was an
authenticated fictional software action, not a clinician's medical assessment.

During analysis, A's patient graph-contribution diagnostic was found defective:
the evaluation adapter reconstructed `RankedHit` without its relationships.
The real graph-only reader had validated graph results, and their graph-channel
contributions survived; fusion dropped edge lists. Original diagnostic0 therefore
meant lost metadata, not zero graph execution. The adapter now retains real
relationships, with a regression. Separate metric **ranked-source-2.0.2**
recomputes only the source-participation fraction from saved real contributions:
graph1.000, hybrid.900, vector0 across ten questions. No edge list is fabricated,
no ranks/latencies/gold/quality scores change, no model is rerun, and the original
2.0.1 artifact tree remains byte-identical. Both temporal and graph corrections
are new-evaluation defects, unrelated to historical zero groundedness.

The analysis-only export has its own302 derived MLflow records and source-study
hash, not302 additional experimental samples. Its redirected PowerShell session
returned1 after INFO messages on stderr although the Python artifact reports
RUN302/302; retain the shell outcome alongside separate artifact validation.
See [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) for measured denominators,
latencies, unresolved semantic limitations and historical preservation.

## R9 startup regression and current integration evidence

A current focused check caught a Windows launcher whose exit did not close its
child server socket,despite the earlier broad-suite pass. Failed cleanup attempts
and a new-test missing-import failure remain in the R9 ledger. The final small
worker change uses CPython's base executable with its venv launcher contract;
an actual-child regression proves ownedPID,same prefix/package version and closed
socket. No privileged process-tree killing remains. Current focused18 tests,
fresh consolidated startup/cleanup and real Chrome main/controlled cases passed.
These failures/fixes concern process ownership,not historical groundedness.

Current R9 source checks/indeterminate findings and authenticated test review are
engineering observations,not clinical adjudication. Actual592 component/22 live
passes,failures,warnings,model restoration and untouched historical/operator
state are separately documented in FINAL_RELEASE_REPORT.md. R8 comparisons and
all historical negative findings are preserved;no prompts/retrieval settings
were retrospectively optimized or study samples silently replaced.
