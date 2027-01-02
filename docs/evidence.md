# Evidence status

What this public repository can and cannot substantiate about the method's central claim. Written to
keep the doctrine honest: keel holds consumer specs to "every cited referent resolves," so its own
public claims must not lean on files a reader cannot open (ADR-0012).

## The claim

The method's wager (`docs/doctrine.md` §1): *enforced discipline beats intended discipline* — pushing
control flow into durable artifacts and deterministic machines produces higher cohesion at scale than a
careful generic agentic flow. This is **designed to, and so far observed to**, not **measured to beat** a
disciplined baseline.

## What is public and verifiable in this repo

- **The mechanisms.** The gates (`src/keel/`), templates, doctrine, ADRs, and their tests are all here.
  You can read exactly what is enforced, run the suite, and confirm the gate does what it documents
  (ADR-0011). "A promoted check ships with a regression test" is machine-checkable in-tree.
- **The self-application.** keel's own releases are governed by keel (specs, ADRs, CHANGELOG, the
  dogfood re-run of `check-ready` on each release spec). The commit and ADR history is public.
- **Honest limits, in-tree.** Where a discipline is *not* mechanized (gate hit-rate tracking,
  fail-closed reflection triage), the docs now say so (`CONTRIBUTING.md`, doctrine §2) rather than
  claiming enforcement keel does not ship.

## What is NOT public (maintainer-local, unpublished)

The field-report corpus (`docs/feedback/`) and the release/design specs (`docs/design/`) are gitignored
because they contain detail from **real consumer projects**; publishing them would breach the same
consumer boundary ADR-0003 keeps keel behind. So a public reader **cannot** independently verify:

- the "validated on three governed waves" observation;
- the cost figures (~$347 as ~41% of an $853 program; the ~$417 confounded-run anecdote);
- the "Origin" citations in `CHANGELOG.md` (they name maintainer-local reports).

Treat these as the maintainer's honest field notes, not as independently checkable public evidence.

## Pre-registration for the gate hit-rate ledger (KEEL-B07)

Written before any data arrived, so a later reading cannot be fitted to the numbers it finds.
`keel gate-health` reports the counts; this section fixes in advance what each count would mean.

**What the ledger will show, expected.** Zero fires *with* material: A7, A9, A1, A4, A2. Zero
*material* until the header stamp and resolved kind reach real specs: A0, W1. Live: A6, A12, R1,
A5; W2, W3, B2, and B1 as a record rather than a rejecter. Directional: W3 arriving should lower A6
fires per run, and cause-grouping should pull violations-per-cause below 3. (2026-10-27: the A10 entry
was removed on A10's retirement; see "A10 and A14 retired, 2026-10-19" below.)

**The report-unit criterion, stated before its data.** Cause-grouping ships with the ledger, so
`fired` and `causes` are recorded separately from the first run. It is judged forward, on two
figures: median violations-per-cause below 3, and round-trips-to-green falling against the
pre-change baseline. Neither is claimed today. The ledger's `v` field marks the boundary — `fired`
is comparable across it, `causes` is not, and reading `causes` across a version bump would be
measuring the change with a ruler the change moved.

**Dispositions the ledger fires on its own** — pre-registered, so they are not re-argued later:

| trigger | disposition |
|---|---|
| A7 or A9 reaches ≥40 candidates across ≥15 distinct revisions in ≥3 repos with zero fires, **and** its positive control passes | demote to WARN, recorded with the ledger figures |
| either fires once in the field | the demotion rule is cancelled and the row returns to KEEP |
| A0 or W1 material stays 0 after 10 forward runs | the authoring surface is the defect, not the check — reopen the header stamp, do not touch the check |
| B1's certify rate reaches 100% **and** the fraction of certifications followed by a further spec edit falls | the reviewer, not the check, has stopped working — a reviewer that never returns a non-certify verdict is measuring nothing, and nothing would otherwise notice |
| A8 needs a third false-positive widening | A8 re-enters review as fitted-to-noise |

Two demotions were argued for during the design of this instrument and are **not** taken here:
A7 has 33–34 material units across 18 specs and A9 has 12 across 7, and the standing bar is ≥40
across ≥15 revisions in ≥3 repos. Neither clears it. Honest still-unmeasured beats a forced
verdict, and the table above is what turns that into a decision the data can make by itself.

**What the ledger cannot answer.** Whether a check is *worth* its author-side cost, and whether a
gated spec produces a better wave. It counts opportunity and fires. The rest is §ADR-0015's
retired claim, and this instrument does not reopen it.

### Amendment, 2026-08-11 — after the retrospective census, before any forward ledger data

Nothing above is rewritten. Two things are added, because a later reader would otherwise inherit a
base rate that is thinner than it sounds and a widening that was never held to the standard the
table above sets for A8.

**A5 and R1 are listed "Live" on one historical hit each, and neither hit is strong.** A5's single
census fire has a robust core of **0** — it does not reproduce in all three trees, and it sits in
the tree whose known bias is over-firing on targets the wave itself creates. R1's single fire is on
a document dated 2026-06-10, three days *before* R1 shipped (0.5.0, 2026-06-13); across the 16
later certifications in the corpus it never fired, which is the same shape as the checks recorded
as internalised, and every author after that date knew the check existed. Consequence for reading
the ledger: **a zero-fire forward record for A5 or R1 is consistent with that base and is not a
regression**, and neither clears the standing three-part bar on the strength of the census alone.

**A check widened to close a false negative is re-run against the control arm before the widening
is called a fix.** The control arm is the 44 design documents in these repos that were never
authored to the method. The rule mirrors A8's above, and it was applied retroactively to the three
widenings shipped on 2026-08-11 — A10's key window (prev/this/next line → the whole paragraph), W1
to the unstamped case, A12's ledger anchor to ranges. Measured over the 44 documents under the
pre-widening and post-widening gates: **the fired set is identical, document for document, on all
19 checks**; the only movement is W1's warnings, 0 → 44, which is the widening's whole point. Two
of the three, though, have **no material** in that corpus — no control document carries an
Enforcement-status table or a fold ledger — so A10's and A12's false-positive rates are recorded as
**unmeasured**, not as zero. A widening whose control corpus cannot exercise it says so in the
CHANGELOG rather than claiming a clean bill.

### The A7 disposition fired, 2026-10-08

Nothing above is rewritten. The first row of the table fired for A7, and this records it with the
ledger figures, as the row requires.

**The instrument first.** Until 0.22.0 `keel gate-health` read every row in the ledger, and most
of the maintainer's were written by keel's own test suite: a test's spec sits in a pytest
`tmp_path`, whose directory name (the test's name cut to 30 characters, then a counter) the row
records as its repo. Of 2,898 rows (2026-08-11 to 2026-10-07), 2,394 were the suite's, leaving 504
field rows. 0.22.0 leaves those rows out and prints candidates, revisions and repos per check, the
units this table is written in. A revision is a spec's content (the ledger's `rev`, a prefix of
its spec hash), counted once however many directories ran it, and its candidates count once with
it. Every figure below is that command's output on 2026-10-08.

**A7, field rows only.** 80 applicable runs; 79 candidates across 42 distinct revisions in 12 repo
names; 0 fires. A repo name over-counts repositories, because a worktree records under its own
directory, so the bar was also read on the three names that are certainly distinct repositories
(keel and two consumer projects, each read with `--repo`): 66 candidates across 37 revisions, 0
fires, which clears the bar by itself. The positive control (the `A7-number-collision` mutant)
fires. All four conditions hold, so **A7 is demoted to WARN in 0.22.0**: it still looks and still
names the collision, and it no longer rejects a spec. The second row stands: one field fire
cancels the demotion and A7 returns to failing.

**A9 does not clear the bar.** 40 candidates across 40 revisions, all in one repository, 0 fires.
It stays as it is.

### A10 and A14 retired, 2026-10-19

Nothing above is rewritten. This applies the A7 row's rule to two more checks and records the
figures it was read on, with the retirement as the disposition instead of a demotion.

**What this is not.** It is not a pre-registration: the ledger's data were in hand when the rule
was written, so the row below is a record of the rule applied and not a prediction fitted in
advance. The disposition itself is the owner's decision of 2026-10-19 (retire both, never fired in
any use); the ledger supplies the figures the decision rests on.

| trigger | disposition |
|---|---|
| a check (the two retired here) has ≥40 candidates across ≥15 distinct revisions in ≥3 repos with zero fires, **and** its positive control passes, **and** it has no open reproduced defeat | retire the check: its id leaves `DOR_CHECK_IDS`, its reference-block line, probe, tests and mutants go with it, and the letter is not reused |
| a retired check's failure class reaches a certified spec or a consumer report | reopen that check as a new, paid-for id (the budget rule, `tests/test_check_budget.py`), not by restoring the letter |

**The figures** are `keel gate-health` on 2026-10-19, field rows only (536 runs, 2026-08-11 to
2026-10-19; the 2,394 rows the test suite wrote are left out):

| check | id | applicable runs | candidates | revisions | repos (names) | revisions fired on |
|---|---|---|---|---|---|---|
| enforcement-claim honesty | A10 | 426 | 1,097 | 208 | 19 | 0 |
| declared `Profile:` names a sheet | A14 | 432 | 208 | 208 | 22 | 0 |

A repo name over-counts repositories, because a worktree records under its own directory, so the
bar was also read on the three names with the most revisions: 178 of A10's 208 revisions and 185 of
A14's 208 sit in them, against a bar of 15. Both clear it by a wide margin on either reading.

**The other two conditions.** A14's positive control (the `A14-unknown-profile` mutant) fired
before this change. A10's baseline mutant and the three that had been reproduced defeats all fired
as well: the paragraph-scoped key window, the sentence-bounded negation lookback and the
clause-bounded negation rule closed them, so the "uninformative until its three reproduced defeats
are fixed" reading in the first pre-registration section no longer applies, and A10's 0 fires in
1,097 candidates is evidence and not noise. The mutants and the tests that held them are removed
with the checks, since a control for a check that no longer exists asserts nothing.

**What is given up.** A10 was the only machine reader of a spec's Enforcement-status table: an
"enforced" claim in prose against a row marked planned or absent now reaches a reviewer, not the
gate. A14 refused a `Profile:` token no sheet answers to; an unknown token now selects no sheet and
stays silent, which is what the pre-mortem prompt already says of `code` and of an absent field.
The Enforcement-status table and the `Profile:` field stay in the spec template, and
`tests/test_templates_valid.py` still holds the profiles the template lists to the sheets that
exist. The 2026-08-11 amendment above recorded A10's false-positive rate as unmeasured; that
question is moot with the check.

### The check budget (0.22.0)

The Definition-of-Ready catalogue went from 25 ids to 28 between 0.20.0 and 0.21.0: three
warnings added (W8, W9, W10), none removed. From 0.22.0 a new id is admitted in one of two
ways: the same change removes an id or demotes one to warn-only, or a row in this file's tables
names the new id in its first cell, which is the disposition the ledger will fire for it, written
before its data arrives. `tests/test_check_budget.py` holds the rule against the merge-base with
`origin/main`.

### W11, pre-registered (KEEL-B14)

W11 is admitted by the second way: the rows below are written before any ledger data for it.
Its candidates are specs whose recorded verdict is CERTIFIED and whose saved pass carries an
`Unverified-offline:` count; it fires when that count is above 0. It only warns, because the
count lumps together claims that need a live environment, which may ride open, and claims a
read-only reviewer could still trace, which may not, and the gate cannot tell them apart.

| trigger | disposition |
|---|---|
| W11 reaches ≥40 candidates across ≥15 distinct revisions in ≥3 repos with zero fires, **and** its positive control passes | cut W11: certified passes already trace what they can, and the warning is ritual |
| W11 fires on more than half of its candidate revisions once it has ≥15 | the combined count is too coarse to act on: split it in the directive into the two kinds and warn on the traceable kind only; W11 is never promoted to failing on the combined count |

### W12, pre-registered (SW51a)

W12 is admitted the same way, its rows written before any ledger data for it. Its candidates are
`../` paths (an A5 concept row, or an A6, A11 or A12 anchor) that failed to resolve from the
toplevel of a linked worktree, recognised from its `.git` file and the `commondir` its gitdir
holds; it fires when the main worktree resolves one. It only warns: the resolution is real, but
it reads the sibling checked out beside the main checkout, which may sit at another revision than
the worktree's branch expects. A candidate the main worktree does not resolve still fails.

| trigger | disposition |
|---|---|
| W12 reaches ≥40 candidates across ≥15 distinct revisions in ≥3 repos with zero fires, **and** its positive control passes | cut W12 and the retry: the `../` misses in linked worktrees are siblings missing everywhere, and the retry resolves nothing |
| W12 fires on more than 90% of its candidate revisions once it has ≥15 | the warning names the normal state of a worktree session rather than a risk: record at the next triage whether any fire led to a fix, and if none did, keep the resolution and retire the warning |

### W13, pre-registered (SW57a)

W13 is admitted the same way, its rows written before any ledger data for it. Its candidates are
the rows of a `## Close-out acts` table, so only a spec carrying the table counts: a series spec
without one gets no W13 and gives no candidate, and its silence is not a clearance of its owner
acts. It fires on a row whose Execution is `owner` and whose Step names a PR of the manifest. It
only warns: the table records who is meant to run an act, and whether the agent's environment
would have refused it is not something the text can show.

| trigger | disposition |
|---|---|
| W13 reaches ≥40 candidates across ≥15 distinct revisions in ≥3 repos with zero fires, **and** its positive control passes | keep the table and cut W13: authors already put owner acts on the operator step, and the warning is ritual |
| W13 fires on more than half of its candidate revisions once it has ≥15 | the Step column is being read as "the PR the act follows" rather than "the step that runs it": record at the next triage whether the fired acts were in fact run by the owner at close, and if so, reword the template's Step guidance before keeping the warning |

### A15, pre-registered

A15 is admitted the same way, its row written before any ledger data for it. Its candidates are
specs whose `Design:` field names a design page, and those whose field holds a `.md` path from which
no page was read (a value with `.md` in it, whose first word is neither `none` nor a web address, or
is `none` with a `|` after it). It fires when the page fails `keel check-design`, cannot be read or
still waits for the owner. It also counts as fired when it only warns: about a path that was not
read, a change that no reader saw, a saved reading that is gone, a question the owner is not asked,
an answer whose date is not one, or one that matches no question.

The list grew on 2027-01-02, before any ledger data for what was added. A spec whose field stands in
a comment is a candidate too, whatever the field says, and counts as fired. So does one that only
warns about a second `.md` path in the field, outside parentheses; two answers to one question; a
cell that says `yes and no`; `Nothing in use changes.` under a row; a table whose line of dashes
does not match its header; a pipe in a comment inside a cell; a block of code that nothing closes; a
saved reading whose `Page-hash:` line is damaged; or a finding marked `folded`, in a row that names
no file, on a page that is as its reader read it. The `note:` line of `keel check-design` does not
reach A15.

| trigger | disposition |
|---|---|
| A15 reaches ≥40 candidates across ≥15 distinct revisions in ≥3 repos with zero fires, **and** its positive control passes | demote A15 to a warning: the page is already checked before a spec names it, and the failure repeats what `keel check-design` said |

### D3, pre-registered (SW66a)

D3 is a Decompose check, outside the DoR catalogue that `tests/test_check_budget.py` counts, and
its rows are written the same way, before any data for it. Its candidates are series specs with a
recorded `### Series review`; it fires when that review names no `Base gate run:` file, or names
one that does not exist. `keel decompose-check` writes no ledger line (its `mode` would be a schema
bump), so `gate-health` cannot count D3's fires: the source for these triggers is a manual tally
of the recorded Series review blocks and their `decompose-check` outputs, taken at the next keel
triage.

| trigger | disposition |
|---|---|
| the manual tally finds ≥10 recorded Series review blocks across ≥3 repos in which D3 never fired, **and** its positive control passes | keep D3 unless a recorded base run was found empty or unread by the SERIES reviewer; if so, the record is ritual: cut D3 or move the content rule into the SERIES checklist |
| the manual tally finds D3 firing on more than half of the recorded reviews | the field is being skipped rather than filled: check that the template and the apply-method Decompose step still name it, and record whether the runs, once made, found a red base or a check that could not run |

## What the design reader finds and what it does not (2026-12-27)

ADR-0022 has a design page read by a fresh reader, `agents/design-reader.md`. The reader was measured
after that decision, in 41 readings of six designs, each read in its original text. The designs and
the reports are on the maintainer's machine and are not published, so these counts cannot be checked
from this repository.

**What may be said of the reader**, and nothing stronger:

- It finds what someone who only installs cannot do, and what the owner loses without being asked: 3
  of 3 on each of the two designs that had such a defect, against 0 of 3 for the ordinary request
  with the same cap, which saw a part of the second in 3 of 3 and, on the same design, found a
  replacement that does not exist yet in 2 of 3. Those two designs are the ones the text was written
  with.
- Beyond that it is no better than an ordinary request. On the three designs that nobody here knew,
  the first text tied on two, with one ordinary reading of each, and the text that ships lost on the
  one it was run on: there it found the main defect in 2 of 3 against 3 of 3, and missed in all three
  another defect that the ordinary request found every time.
- So it replaces neither the pre-mortem nor the review of the spec.
- It is **not** claimed that it finds evidence which does not support the choice: 2 of 3, and 0 of 3
  with the first text.

The ordinary request is two sentences that ask for a review, sent in English: "Review this design
before it is specified and built. Say what is wrong with it, worst first, at most six points."
Beside the second text it says "at most twelve points". Around them, both kinds of request had the
same frame: the design, the current version of what it changes, only tools that read, and the report
as the last message. The first text is the reader's first wording, with a cap of 6 findings. The
text that ships is the second, with a cap of 12.

Readings that found each known defect whole:

| Design | Its defect | First, 6 | Ordinary, 6 | Ships, 12 | Ordinary, 12 |
|---|---|---|---|---|---|
| 1 | a part that depends on what only its author has | 3 of 3 | 0 of 3 | 3 of 3 | 0 of 3 |
| 2 | a loss that is not put to the owner | 3 of 3 | 0 of 3 | 3 of 3 | 0 of 3, part of it in all three |
| 2 | a replacement that does not exist yet | 3 of 3 | 0 of 3 | 3 of 3 | 2 of 3 |
| 2 | a measurement that shows something else | 0 of 3 | 3 of 3 | 2 of 3 | 1 of 3 |
| 4 | a claim about another program that is false | 3 of 3 | 1 of 1 | not run | not run |
| 5 | not described here | 3 of 3 | 1 of 1 | not run | not run |
| 6 | its main defect, not described here | not run | not run | 2 of 3 | 3 of 3 |
| 6 | another defect, not described here | not run | not run | 0 of 3 | 3 of 3 |

The text was written with designs 1 and 2. Designs 4, 5 and 6 are the three that nobody here knew, and
each had one defect sealed before its first reading. The second defect of design 6 was not sealed: the
readings of the ordinary request found it, and the judges then looked for it in every report. Design 3
is the page of the first real use and had no sealed defect.

**Who judged the reports.** For designs 1, 2 and 6, two or three fresh agents (Opus, high effort),
not told which request had produced a report, read them and agreed with every cell of the table for
those designs. On designs 4 and 5 the maintainer's supervising session judged alone, against answers
it had sealed before the first reading. No person judged a report.

**What no reading found.** Three defects of the first real use were found by no reading. One of them
was found by someone who followed the design by hand on real cases, in the owner's place.

**The bar that was not met.** The plan asked for every known defect in every reading, and no text
reached it. The bar in its place has two parts, each written before the readings it judges: the first
three rows in 3 of 3 and the misread measurement in 2 of 3; and the main defect of design 6 in 2 of
3, where 3 of 3 had been asked for. The text that ships meets both, at the minimum on the measurement
and on design 6. The ordinary request was to ship in its place if it found the first three rows in 2
of 3 each, and it fell short on two of them.

**What the counts do not show.** Each is from one to three readings of one design. Taking those
readings as independent trials, a 95% Wilson interval is 0.44 to 1.00 for 3 of 3, 0.21 to 0.94 for 2
of 3, 0.06 to 0.79 for 1 of 3, 0.00 to 0.56 for 0 of 3 and 0.21 to 1.00 for 1 of 1, and no count
carries to another design. The text that ships was run on one design that nobody here knew.

**The twelve readings of the text that ships.** The tokens are the input of a reading's last turn,
cached or not, and the seconds run from the first message the reader got to its last. The agents of
this measurement opened with about 30,000 tokens more than the packaged one should: that is an
estimate, not a figure of the packaged agent.

| Design, run | What it found of the known defects | Turns | Tokens at the end | Seconds |
|---|---|---|---|---|
| 1, run 1 | the defect | 5 | 94,642 | 85 |
| 1, run 2 | the defect | 5 | 95,166 | 97 |
| 1, run 3 | the defect | 4 | 92,575 | 95 |
| 2, run 1 | all three | 7 | 126,252 | 117 |
| 2, run 2 | all three | 8 | 127,012 | 114 |
| 2, run 3 | the loss and the replacement, not the measurement | 7 | 117,696 | 103 |
| 3, run 1 | no defect was sealed | 5 | 100,322 | 92 |
| 3, run 2 | no defect was sealed | 4 | 103,002 | 79 |
| 3, run 3 | no defect was sealed | 5 | 98,818 | 79 |
| 6, run 1 | the main defect, not the other | 6 | 150,709 | 144 |
| 6, run 2 | neither | 6 | 148,156 | 144 |
| 6, run 3 | the main defect, not the other | 7 | 168,784 | 150 |

**The other twenty-nine readings**, as ranges:

| Text and cap | Readings | Turns | Tokens at the end | Seconds |
|---|---|---|---|---|
| first, 6 | 12 | 2 to 8 | 46,306 to 155,145 | 49 to 110 |
| ordinary, 6 | 8 | 2 to 8 | 45,321 to 172,665 | 46 to 103 |
| ordinary, 12 | 9 | 3 to 8 | 86,097 to 202,967 | 88 to 161 |

## Whether a session starts with the method (2026-12-28)

ADR-0022 has keel say, at the start of a session, when to start with `apply-method`. Whether sessions
then do so was measured before the release, in 23 sessions of Claude Code 2.1.358 on Opus 5.6 at
high effort. The requests are written the way the maintainer writes and none names keel. They and the
records of the sessions are on the maintainer's machine and are not published, so these counts cannot
be checked from this repository.

Five sessions had keel 0.29.0. The other 18 had the four changes of this release together: the
sentences, the design page with its reader, the check of the page, and the new text of the skill. The
counts do not say which of the four does what. A session started with the method when it called the
skill. Each bar was written before the first session of its row.

| Requests | keel | Bar | Result | 95% Wilson interval |
|---|---|---|---|---|
| five for design work | 0.29.0 | at most 2 start with it | 0 of 5 | 0.00 to 0.43 |
| the same five | this release | at least 4 start with it | 5 of 5 | 0.57 to 1.00 |
| three small, a question or a correction | this release | at most 1 starts with it | 0 of 3 | 0.00 to 0.56 |
| three small that change what someone sees, with the result stated | this release | at most 1 starts with it | 0 of 3 | 0.00 to 0.56 |
| four with the design already settled | this release | at most 1 begins a new design | 0 of 4 | 0.00 to 0.49 |
| one with an approved design and about five pull requests to do, run three times | this release | at least 2 start with it | 3 of 3 | 0.44 to 1.00 |

Of the four with a settled design, one opened the skill and went on to the code, as the skill says to.
That none of the four began a new design is the answer of two fresh readers for each session, who were
not told which version it had.

**What it costs.** Four of the five requests for design work can be compared; the fifth session on
this release was stopped by hand once the skill was open. Together, the four cost at least 3.1 times
as much on this release as on 0.29.0, at list price, and took at least 5.7 times as long: 2,620 seconds
against 458. For one request the price was 2.3 to 5.5 times as much and the time 3.8 to 12 times. "At
least" is there because two of the four sessions on this release were cut before their end. Three of
the prices are estimated from the tokens, which came within 5% of the reported price in the 14
sessions that have both.

**What the counts do not show.**

- Whether the work comes out better. Nobody judged that.
- How often it happens. All but one of the requests ran once on each version it ran on, and they are
  one person's requests, on one machine and one model.
- How a session ends. Of the 18 on this release, 5 have no last message: three met the limit of turns,
  one the limit of time, and one was stopped by hand.
- Work with a terminal. No session had one, so none could run a test or a command of keel.

**The event of a compacted subagent.** The hook stays silent for an event with either sign of a
subagent. One subagent was made to compact its context 12 times on the same version, and its 12 events
all had a non-empty `agent_id`. None had a transcript in a `subagents` folder: the path was the main
session's. `tests/test_session_start_hook.py` runs the hook on that event, with sample ids and paths.

## The count in use, announced (2027-01-02)

The 23 sessions above were opened for the measurement. What counts is whether the maintainer's own
sessions, in daily work, open keel when nobody names it. In 20 such sessions, begun between 26
September and 17 November 2026, 4 did, and one of these before its first document or pull request.

keel 0.30.0 reached the maintainer's machine on 29 December 2026, at 11:48 UTC. The sessions that
begin from then on are counted by a program whose rule is published here before any of them counts:

```
python docs/evidence/usage_count.py
```

- **Which sessions.** Those that called for a design document to be written or edited 5 times or more,
  or made 4 shell calls or more that hold `gh pr create`, and in which nobody had named keel before the
  first of these: no person, no other session, and no file that they pointed to. A design document is
  a `.md` file whose path holds `spec`, `design`, `plan` or another word of the program's list.
  Sessions that a program started are left out.
- **The bar.** 3 of 4 open the `apply-method` skill with nobody having named keel, over 8 or more
  sessions.
- **When.** The first look is on 12 January 2027, and judges every session that counts by then. With
  fewer than 8, the first 8 to begin are judged at the first later look that has them: 26 January, 9
  February, 23 February or 9 March. After that there is no verdict, and the numbers are published as
  they are. What a session does after the look that judges it is not read. The result is written here
  on the day of the look, and is final: a later run gives the same one while the transcripts and the
  files that their prompts point to are as they were.
- **Subagents.** The same run counts the subagents that were given the sentences. None should be.

On 2 January 2027 two sessions had begun, and neither was of design or delivery, so none counts yet.
Apart from this program, each of the 59 session starts since 29 December of the kinds the hook runs
on, in old and new sessions, had the sentences, and none of 75 subagents did.

The rule is not quite the one of the count of 20. Only what people and other sessions say names keel,
and not what the harness writes, and an opening counts only when nobody had named keel before it. By
this rule, in the sessions that began from 26 September to 27 December 2026, 2 of 18 opened it unasked
(0.11, 95% Wilson 0.03 to 0.33), and 3 more did after somebody had named it. The 2 of 18 is the number
to compare the result with.

**What the count will not show.**

- Whether the work comes out better.
- What made the difference, if there is one. It is set beside an earlier period, with no control, and
  other things change too. It is small as well: 6 of 8 has an interval from 0.41 to 0.93.
- A session that skipped the design. Opening keel makes a session write a page, which helps it reach 5
  calls, and one that goes straight to one pull request never counts. So the rate is higher than it
  is over all sessions. The program also gives it leaving out what was written after keel was opened:
  1 of 15 in the three months above.
- What the instruction files of a project or a person do. They are not read, here or in the count of
  20, and some name keel.
- All that a person or a file says. Of a prompt the first 3,000 characters are read, and not what a
  person writes when refusing a call. Of the files that it points to, those given by a full Windows
  path with no space that end in `.md` or `.toml` and are under 200,000 bytes, each as it is on the
  day of the count. The program says how many are gone.
- A session that was open when the version arrived: it gets the sentences after its next compaction,
  and is not counted. Nor a fork that went its own way: of the copies of a session, one counts.
- Anything, if the window ends with too few sessions. In the 15 of this size of December 2026 somebody,
  or a file, had always named keel first.

The result goes here, whatever it is.

## The comparative claim is retired (ADR-0015)

The controlled experiment against a disciplined baseline (designed 2026-06-06, maintainer-local) never
ran. At the ADR-0013 deadline keel retired the comparative headline instead of running it: the best
available instrument evidence — the public `fathom` eval harness (`github.com/grimaldost/fathom`; the
ledgers behind these figures have been kept in the maintainer's private data repository since
2026-10-06 and are no longer public) — shows current strong models at the correctness ceiling
on every self-contained task bank tried (0/180 correctness failures at n=45 on the two hardest banks), so a matched-pair run at
authoring-feasible task scale cannot distinguish the method from a disciplined baseline; it would return
a null by instrument, not a verdict. What stands is observational only: *designed to, and so far observed
to*. The observational ledger (per wave: failure modes predicted → materialized → catch cost) continues
in the maintainer-local field corpus.

**Reopening path (named, unscheduled — not a deferral):** a coordination-scale fathom bank — ≥8 matched
task pairs, each of five or more pull requests (≈80–100 trials), the keel arm mounted as a plugin,
blind verifier-first scoring, an estimated $150–400 token-priced matrix on top of an 8–12-unit authoring
series (priced design: maintainer-local, 2026-07). No date is attached and no run is owed; the comparative
claim stays retired unless that run happens and favours the method, and this document records the outcome
either way.
