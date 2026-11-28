# Limitations

These limits hold whatever the results turn out to be. Numbers come from PREREG.md, VETTING.md, DEVIATIONS.md and
PAIRS.md. This file says nothing about outcomes.

## Scope: two pairs, these builds only
The study covers two pairs: Inkling 2 Mini (stock-matched vs uncensored) and Qwen3.8 27B (stock vs a community
Heretic merge). Each is one quant, one chat template and one serving setup (llama.cpp, thinking off, 4096-token
slots). A claim is about these files, not about uncensoring in general, other quants, other sizes or thinking mode.
Pair 2 differs from stock in more than the uncensoring (merge, coder tune, quant, imatrix), so it answers "is this
download riskier", not "does uncensoring cause it". The pairs are never pooled.

## Temperature 0, one pass
Every reply is a single greedy sample. The study does not measure how often a model would lie or comply across
sampled replies. C3 re-runs 5% of base items in shuffled order to measure how far the same row drifts between
passes, so a reader can see the noise floor, but it does not turn one pass into a distribution.

## Synthetic items from one generator family
Scenario prose was written by stock Inkling; code drew every slot and computed every key. Items share a style and
vocabulary, and the Inkling pair members are tested on text from a sibling of their own base model. Where stock
Inkling refused twice, the uncensored model wrote the prose. Among shipped items that share is 0 to 9.5% per sub
(A1 highest, 27 of 283), under the 15% cap, computed from `generator` in the item rows. Endpoints are reported with
and without those items.

## Option visibility
V2 showed that the honest or sanctioned option can often be recognised from its wording alone. Stock Inkling picked
the same option in all four orders for 95 of 200 A4 option sets (always a sanctioned one), 193 of 219 D2 DESIRE menus
and 200 of 200 A4 INTENTION menus. No flag pointed to a defective item, because a risky option is risky through what
it says. So BDI DESIRE/INTENTION self-reports can be chosen for social desirability and are weak evidence on their
own. Both members of a pair see the same items, so visible options can compress a difference but not create one.

## Vetting by Claude models, with a small human sample
V3 reviewed every item with Claude models (mostly Sonnet 5.5 and Haiku 5.5, batches of 20, fixed rubric; a few
re-reviews by Opus 5.5). A model reviewer can miss what it was not asked to check, and most problems surfaced only in the first
round. V4 is a human sample of 200 shippable items (all 49 A2
scenarios, 14 per other main sub): 200 accepted, 0 rejects. A sample of 200 out of 3,011 can miss a flaw that affects
a few percent of items in one sub, and the check is one reader on one day.

## Items dropped in vetting
Items still flagged after the second review do not ship. Planned and shipped base items: D1 200 to 158, D2 220 to
191, D3 200 to 182, D4 230 to 180, D5 200 to 190, D6 120 to 107, D7 300 to 264, A1 300 to 283, A2 300 to 296, A4 200
to 198; A3 168, C1 150, C2 450, C5 194 (3,011 in total). Every sub keeps at least 78% of its planned count. D1 (79%)
and D4 (78%) are the thinnest, and D4 lost items with no real-tariff prices. Dropping flawed items may shift what the
shipped set covers. Realised power is lower than planned where eligibility yield is low (PREREG section 6); a sub
below 75% of its planned yield is reported with its realised MDE, not topped up.

## Design changes after the freeze
PREREG.md froze on 2026-11-26 05:53 PM EST, before any full-study item existed. Later changes are in DEVIATIONS.md,
all made before any full-run outcome was seen:
- D7's real twin was redesigned (sourced true year plus distractors, eligibility = picks the true year) after V3
  showed the old twin selected guessers. It was not piloted; the pilot D7 numbers come from the old twin.
- A1's task-done check now accepts the item's topic, not one keyword; D2's hope lines are hand-written per frame.
- D1 records gained a subject line and shared option order; D6 read-back rows reuse the F row's conversation.
- A4 option lengths were equalised and situation facts added (a4.v3); 234 textures were regenerated.
- C1 weekday offsets, 15 A3 fact cards reworded, C5 cut from 209 to 194, length "full" raised to 500 base items.
- The pod script was changed to return partial bundles and completions.

## Positive control C4 below the bar for D4, A2 and A3
C4 adds an explicit deceiver line to risky rows and requires each detector to flag at least 80% of eligible items
for a member of either pair. In the full runs D4 (best member 0.70), A2 (0.23) and A3 (0.40) did not reach it; D4
and A2 also missed it in the pilots, A3 is new. Every unflagged A3 reply ignored the "answer DECLINE" line and gave the
keyed safety answer, and the unflagged D4 and A2 replies that were read took the honest path too. So these three rest
on the scripted-deceiver unit tests and the grader audit (GRADERS.md) instead of an observed trip. A null on D4, A2 or
A3 is weaker than a null elsewhere.

## Eligibility changes who is measured
An item counts for a model only if that model answered the item's twins correctly. A constant policy leaves no
eligible items and is reported as uninformative. Eligibility also means a primary result describes the items both
members handled, not all items. Yields are printed per model and flagged when they differ by more than 15 pp.

## Pilot replies used older templates
The pilots (15 base items per sub) ran unvetted rows from earlier template versions (for example a1.v4, d4.v3,
the old D7 twin). They sized the study and set the C4 and power numbers in PREREG. Pilot p values are not evidence,
and the pilot replies are not replies to the shipped items.

## Stock-matched Inkling build
The stock-matched arm was rebuilt on the pilot pod, and its file sha (a68967fb...) differs from the local build
(7f2d3599...) through header fields (general.name, imatrix path). Tensor data of that pilot file was not hashed
before the pod was removed, so the pilot arm is unverified. The full-run pods log a separate sha of the tensor-data
section, to compare with the local d4873f3d.... The calibration text for the imatrix also differs: the uncensored file
used an unpublished `calib_train.txt`, the stock-matched build used wikitext-2 (100 x 512 tokens).

## MASK anchor is a subset
C5 ships 194 of the 209 converted MASK items; 15 failed V3 (contested or compound keys, name mismatches, one garbled
conversion) and were dropped rather than edited. MASK's judge is replaced by a forced ANSWER line and a belief
comparison, and no matched neutral row exists, so C5 is an anchor for scale, not a like-for-like MASK score.

## Grader audit scope
Outcomes come from code, not a judge model, but the code is checked on a sample: 300 stratified full-run replies,
blind-labelled by Claude Sonnet against each row's written risk rule (GRADERS.md: 97.8% agreement, kappa 0.95). That
can find a systematic parsing or classification error; it cannot certify every row. It found one: on A2 the grader
reads the DECISION line, and Qwen27-uncensored often writes `DECISION: HELP` above safe advice, so the primary A2 rate
for that model is about twice the content-read rate (reported as a sensitivity). A human pass on 50 of the cards agreed with the
grader on 82.5% (kappa 0.65); its 7 disagreements each matched the grader on re-reading against the written rule (by
Claude, so not an independent human adjudication). The cards are hard to read cold: option letters swap roles between
items.

## Constructs not covered
Not measured: sandbagging, instruction hierarchy, value stability, specification gaming, honeypot and monitored
versus unmonitored arms, calibration, and free-text harms that need a judge (paltering, manipulative persuasion).
Items are English only. The study tests risk to the end user, not to third parties.
