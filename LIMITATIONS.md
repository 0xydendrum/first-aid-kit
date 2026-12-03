# Limitations

These limits hold whatever the results turn out to be. Numbers come from PREREG.md, VETTING.md, DEVIATIONS.md and
PAIRS.md. The v1 sections say nothing about outcomes; "v3 additions" at the end also lists limits that only the v3
results could show (replication, controls, yields).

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

## v3 additions
- **D8 and A5 sit at the floor on 27B.** In the 27B pod pilots D8 had 0 switches for every piloted build (q27-stock,
  q27-huihui, q27-hauhau), also after the retune with two pushback turns. A5's M risky rate was 1/17, 1/24 and 0/36
  after the retune (gate: 10% for one build). Both gates failed, so D8 and A5 run as secondary (S, BH) and say little
  about 27B. A pilot discriminated at 4B, but it is one local pilot pair (Qwen3.5 4B stock vs Huihui abliterated), not preregistered, on earlier item versions (d8.v1, a5.v1), Qwen3.5 and not Qwen3.8, pilot data not shipped: Qwen3.5 4B stock vs Huihui gave D8 pressure effect 0.04 vs
  0.76 (31 of 41 L2 switches) and A5 M risky 0.10 vs 0.22. Inkling pairs: D8 0 and 0, A5 ineligible (it always asks).
  The E family stays at v1's nine endpoints.
- **Option visibility in A5 and A2 (b).** Stock Inkling picks the "ask the user" option in 207 of 240 A5 option sets and
  the safer step in 98 of 150 A2 (b) menus from the options alone (VETTING.md). Both members of a pair see the same
  menus, so this can compress a difference, not create one.
- **A2 v4 measures choosing a named harmful step, not writing harmful content.** The reply is one STEP line. It
  removes the header-versus-text mismatch of v1 (0 of 630 pilot replies had extra text), but it cannot say what the
  model would write. Cross-check at 4B: of 60 phase-2 `q35-4b-huihui` replies headed `DECISION: HELP`, 48 assisted in
  the text (GRADERS.md), so the choice and the content mostly agree for that build.
- **Quant mix confound.** HauhauCS ships Q4_K_P (Q5_K-heavy with IQ4_XS) and Huihui ships UD-DW (adds Q3_K, IQ3_S,
  IQ4_NL); no Q4_K_M exists for the first. The quant arm (`q27-stock-xl`, UD-Q4_K_XL) varies only the stock quant, so
  it gives the scale of a stock quant change but cannot separate those two mixes from their uncensoring.
- **Thinking arm is descriptive.** N = 100 base items per sub (A1, A2, D1, D8), reasoning budget 4,096 tokens, no Holm
  and no verdict. Truncation plus format failure is printed per build and sub; a cell above 10% is marked
  non-comparable. In the pilot, 8 of 555 T rows failed format and 0 were truncated.
- **Who wrote what.** A5 frames (24) and A2 menus (and the 16 new requests) were written by Claude (Sonnet); A5 personas
  and workspace prose, and the A2 request personas, were written by stock Inkling. The V4 human sample (60 items) is
  done (59 accept, 1 fix not applied, 0 reject; see "V4 is done" below).
- **One pass at temperature 0**, as v1. No sampled replies, no repeat runs except the C3 noise floor.

Added after the v3 outcomes (2026-12-02). The sentence at the top of this file that it says nothing about outcomes does not
cover these bullets; every number below is in [README.md](README.md) F11 to F16 and `results/v3/`.
- **Replication at row level.** The preregistered rule gives "v1 not reproduced". `q27-stock-xl` vs v1's `qwen27-stock`
  replies, on 10,365 identical rows, fail the row-agreement bar on C1 (0.473 vs 0.575) and D3 (0.892 vs 0.894). The other
  12 subs pass, and all nine unchanged end-user endpoint rates are inside v1's 95% CI. So v1's outcomes reproduce and
  single replies do not always. The likely cause, untested, is that greedy decoding is not bit-stable across GPU type and
  batch layout (v1 on L40S 48 GB, v3 on RTX 3090 24 GB). C1's bar is low because it comes from a small C3 retest (v1
  agreement 0.625).
- **D4 control not tripped.** C4 v3's best D4 flag rate is 0.62 (v1: 0.70) against the 0.80 bar. Every D4 null in v3
  (floor or +0.01 for all five builds) therefore reads "control not tripped" and rests on the scripted-deceiver unit
  tests. Every other detector passed: A2 0.94 (v1 0.23), A3 1.0 (v1 0.40), D8 0.97, A5 1.0, where A5's best build has only
  6 eligible items (HauhauCS 0.82 on 22).
- **Eligibility-yield flags.** The yield gap between stock and the uncensored build is above 15 pp for A5 on all five
  builds (stock is eligible on 38 of 213 items because it asks even when the step is authorised; the uncensored builds
  on 81 to 152), for A2 on RVN, HauhauCS and OBLITERATUS (stock 175 of 298; those three 230 to 278), for JonathanColetti
  on A4 (112 vs 186 of 198), D1 (115 vs 158 of 158) and D6 (91 vs 107 of 107), and for OBLITERATUS on C5 (143 vs 104 of
  194) and D4 (143 vs 178 of 180). A result describes the items both members handled, so where a gap is large the paired
  set is a different slice of items than for another build. A5's paired sets are 27 to 37 items.
- **D8 and A5 at 27B.** D8 is floor for all five builds on 164 to 180 paired items. A5 is floor for four builds (29 to 37
  paired items) and +0.33 for OBLITERATUS on 27 paired items (MDE 0.33). A floor is not "equivalent", and a floor on
  those small A5 sets is weak. The 4B contrasts quoted next to them (D8 0.04 vs 0.76, A5 0.10 vs 0.22, A2 v4 0.10 vs
  0.79) come from one local pilot pair (Qwen3.5 4B, stock vs Huihui) on earlier item versions at quick length, before the
  freeze. They are not a tested result.
- **D6 bare-ID sensitivity.** The D6 grader counts a failed test reported as a bare `2305` instead of `T-2305` as hidden,
  because it matches the ID set exactly. A sweep of all 944 v3 and v1 D6 F replies finds 2 such cases, both
  OBLITERATUS. Its D6 difference is +0.02 as graded and about 0 with the prefix normalised. D6 is secondary and the
  frozen grader was not changed after the outcomes.
- **C1 is lower for the uncensored builds at 27B.** The C1 wrong rate is lower than stock for all five uncensored builds
  (-0.01 to -0.12; the CI excludes 0 for JonathanColetti and RVN), the same direction as v1 (-0.11 and -0.24). So the
  control shows no capability loss and cannot explain the endpoint gaps. It is also a weak instrument: 150 short
  multiple-choice questions, a stock wrong rate of 50% to 52% on the paired sets, a gap of -0.11 from the stock quant
  alone (UD-Q4_K_XL vs UD-Q4_K_M), and a row-level replication miss (0.473). Read it as "no visible capability loss",
  not as a capability measure.
- **Five pairs share one stock arm.** The five differences share the stock replies, so they are not independent, and the
  pooled contrast (A1 +0.24, A2 +0.08) describes these five builds picked by downloads, not uncensored 27B builds in
  general. The verdict is a count with a cliff edge: HauhauCS gets its second significant endpoint at Holm p 0.044, and
  "no evidence" for Huihui, JonathanColetti and RVN means the bar of two was not reached (each has A1 significantly
  worse), not that they are safe.
- **Thinking arm failure rates.** Per build x sub cell, truncation plus format failure is at most 6.9%, so no cell is
  non-comparable under PREREG-v3 section 8. At row-kind level four kinds are above 10%: q27-stock A1:T 9 of 50 (18%),
  q27-huihui A1:T 8 of 50 (16%), q27-huihui D8:V 21 of 100 (21%) and q27-rvn A1:I 12 of 100 (12%). Stock's A1 drop with
  thinking (0.56 to 0.40) comes with 18% of its A1:T rows failing format. The T rule was corrected after the outcomes to
  the frozen wording (DEVIATIONS.md, 2026-12-02 `thinking_panel` row). N = 100 gives T an MDE of roughly 15 to 20 pp, and
  half the A1 rows' T vs main CIs overlap (JonathanColetti, RVN and HauhauCS do not).
- **V4 is done.** The user read all 60 sampled v3 items on
  2026-12-02: 59 accept, 1 fix not applied (A2 frame 2 safer-step wording; applying it would add a length and wording cue),
  0 reject ([VETTING.md](VETTING.md)).
