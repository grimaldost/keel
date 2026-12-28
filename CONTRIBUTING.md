# Contributing to keel

keel improves by dogfooding its own "close the loop" principle on itself.

## The loop

1. **Feedback in** — each application of keel drops a report in `docs/feedback/<date>-<source>.md`
   (format in `docs/feedback/README.md`).
2. **Triage** — cluster reports by underlying cause (`src/keel/templates/reflection-triage.md`).
3. **Promote** each recurring / high-cost trap to exactly one home:
   - a **template / doctrine** edit (`src/keel/templates/`, `docs/doctrine.md`),
   - a **new / upgraded gate** (`src/keel/`, wired in `cli.py`, tested),
   - or an **ADR** (`docs/adr/`).
4. **Record** in `CHANGELOG.md` under `## [Unreleased]`; the release cut **bumps SemVer**
   ("Release discipline" below). *Machine-enforced:* railform's changelog gate, in CI's
   `railform` job, charges every commit of a PR that touches a shipped-kit path
   (`src/keel/templates/**`, `docs/doctrine.md`, `agents/**`, `skills/**`, `commands/**`,
   `hooks/**`; the rows are `changelog.records` in `railform.toml`) to `CHANGELOG.md`: the commit
   adds an entry line there, or carries the trailer `Changelog: none (<reason>)`. The version-site check proves the
   eight sites agree, never that any of them moved — this is the complement, and an unrecorded
   promotion is uncountable. The check is per commit, so a PR that records its promotion in one
   commit but ships it in another needs the trailer on the second.

## Gate health (closing the loop)

So "a bug bites once", these hold. Be honest about which are machine-enforced and which are
maintainer disciplines — the repo should not claim enforcement it does not ship (A10, retired
on 2026-10-19, once linted a spec for exactly that over-claim):

1. **Every promoted gate ships a regression test** that fails on the originating defect and
   passes after the fix — no gate lands without the test that proves it bites. *Machine-enforced:*
   the suite (and CI) runs it; the version-site check and the cli-reference-coverage test are the
   same idea applied to cross-artifact drift.
1a. **Every check carries a positive control** — `tests/fixtures/adversarial/` holds one realistic
   spec that fires nothing plus one minimal edit per check that must make exactly that check fire
   (set equality, not membership). A check that has never fired in the field is either sharp and
   internalised or broken, and those look identical from outside; the corpus is what tells them
   apart, and it costs a pytest run rather than a measured trial. A mutant that does NOT fire is a
   reproduced defeat, marked `xfail(strict=True)` with its mechanism — until it passes, that
   check's silence is uninformative and no keep-or-cut argument may rest on it. *Machine-enforced:*
   the suite, including a coverage assertion that every catalogued check has a control.
2. **A tool-wrapping gate asserts the tool ran to completion**, not just error-count ≤
   baseline (a fatal early-exit emits fewer errors and would false-pass). *Machine-enforced where
   the gate is wired.*
2a. **A check that reads a line window or neighbourhood is tested against the shipped template's
   own artifacts** — the 0.11.0 A10-adjacency lesson: window logic that only ever saw synthetic
   fixtures false-fires (or dozes) on the very template the kit ships. *Maintainer discipline at
   review time.*
3. **Track each gate's hit-rate** — a gate that has fired zero times across N series is a triage
   input: sharpen it, or cut it as decayed ritual. *Machine-recorded:* `keel check-ready` appends
   one line per run to a local ledger and `keel gate-health` reads it back
   (`docs/cli-reference.md`), leaving out the rows keel's own test suite wrote. Read it in three
   states, not two — a check with **no applicable runs** never had an opportunity and its silence
   says nothing in either direction; only a check with applicable runs and no fires is evidence of
   anything. The ledger records the counts; the disposition is still a judgement, and the standing
   bar for a cut is opportunity **and** a positive control **and** no open defeat, all three.
   Where `docs/evidence.md` pre-registered a disposition, the ledger decides it: A7 was demoted to
   WARN that way in 0.22.0. A10 and A14, which never fired in any use, were retired on the owner's
   decision of 2026-10-19 against the same bar (`docs/evidence.md`).
3b. **The check catalogue grows only when something pays for the new check.** A new
   Definition-of-Ready id lands with an existing id removed or demoted to warn-only in the same
   change, or with a pre-registered row in `docs/evidence.md` naming the disposition the ledger
   will fire for it. One check per finding is how a gate grows until nobody reads it.
   *Machine-enforced:* `tests/test_check_budget.py`, against the merge-base with `origin/main`.
3a. **A measured null is scoped to what was measured.** A pre-mortem ablation found *danger
   framing* inert in agent-directed prose. That is not a licence to delete the `blast_radius:`
   field, whose text names *what else the fix reaches* — target naming, the highest-value measured
   property in that same body — nor to touch doctrine's blast-radius language, which routes a
   human's second-pass decision and was never in the study's scope. Recorded here as a
   **non-change**, with `tests/test_consumed_lines.py` pinning the field's target-naming form so
   the register cannot drift later into the thing the null was actually about.
4. **Reflection-triage should gate the next series** — recurring traps promoted before the next
   DoR. *Maintainer discipline, not yet mechanized:* `check-ready` does not read a triage state, so
   nothing blocks a spec on an untriaged backlog; the operator holds this by hand.

## Body budgets

Six budgets cover five shipped bodies that are dispatched or read **in full** every time they are used, and each has
only ever grown — one clause per finding. Each now carries a number, enforced by
`tests/test_body_budgets.py`:

| Body | Cap (words) | Why it is capped |
|---|---|---|
| The pre-mortem directive block — the fenced prompt in `src/keel/templates/pre-mortem-prompt.md` | 2,050 | dispatched on every pre-mortem; the most expensive prompt in the surface, and since ADR-0017 the only copy of it |
| The spec-template's italic gate-contract notes (`src/keel/templates/spec-template.md`) | 500 | read by every author the scaffold reaches. Ratcheted from 925 when the duplicated notes moved to their one home |
| The bundled agent wrapper (`agents/pre-mortem-review.md`) | 550 | identity + dispatch + output contract only (ADR-0017); the directives live in the template |
| The Definition-of-Ready sheet's PROSE (`src/keel/templates/definition-of-ready.md` minus its fenced reference block) | 950 | read end-to-end at adoption and by every reviewer. Set at the measured size |
| Each entry of that sheet's reference block, per check | 61 | the block's length is a function of the CHECK CATALOGUE, not of prose discipline — a test makes a new letter mandatory there — so capping the sheet as one body made every check the gate gains cost prose budget forever. Capped per line instead, at the measured maximum: the catalogue grows only when paid for (Gate health 3b), and a line may not sprawl |
| The method playbook (`skills/apply-method/SKILL.md`), front matter included | 1,227 | read whole by every session that designs a change or runs the method. Set at the size it had before the design steps came in, so that they displaced text |

One more body has a cap outside this table: the design reader (`agents/design-reader.md`), 450 words
of directives, in `tests/test_design_reader.py`. Its text was measured, so that test also pins the
file's hash: it changes only with a new measurement.

The DoR caps are deliberately set where the body actually is, not where it should end up: the
remaining candidates (Part-B prose beyond the reference block, the certification framing, the
operator close) are held behind a measurement that has not run, and a cap chosen to force an
unlicensed cut would be a verdict dressed as a budget. The split into prose-and-block is a
re-aim, not a raise: the sheet measures 948 prose words and 698 block words today, and the
block half is now bounded per entry rather than in total, because a lookup table whose length
the check catalogue determines cannot also be a prose budget without one of the two winning.

The rule the caps enforce: **a promotion that adds prose to one of these bodies names the one it
displaces or merges into**, in the CHANGELOG entry that ships it. That rule was already stated and
was already failing — the drift guard's marker count went 22 → 33 → 34 across six ADRs, one clause
per finding — because nothing made the cost visible at edit time. A cap is not a target: an edit
that lands under it still owes the displacement.

Raising a cap is a recorded decision with its reason in the CHANGELOG, not the way to make a red
suite green. The pre-mortem directive body carries one further constraint: new text enters it only by
displacing at least as many words of that body in the same change, so its word count never rises;
review holds this, since the suite enforces only the cap. This replaces the wait on the ablation of
backlog KEEL-B09, which ran twice and settled nothing.

## Release discipline

A post-certification change to an open release lands as a **spec amendment section** (inside a
section headed exactly `## Amendment` or `## Amendments`, an item naming the `§N` it amends, with its
own acceptance criterion), never as an unnumbered rider on the release commit — the coordinate system stays
current (doctrine sharpening 2), and every shipped behavior change keeps a numbered section a
commit can cite. (The 0.11.0 release itself broke this once —
the A10 adjacency fix rode the release commit with tests but no §; panel ARCH-8.)

The release pre-mortem's record states whether the cross-vendor enrichment panel (standing
non-blocking practice since 0.9.0) ran; skipping it stays legal but is a recorded decision, not an
omission — the 0.12.0 release skipped it silently and nothing flagged the empty slot.

**A released version carries an annotated tag, laid at wave close.** After the release's last
PR merges, tag that merge commit (`git tag -a vX.Y.Z <release-merge-commit> -m 'keel X.Y.Z'`)
and publish it (`git push --tags`). Annotated, because a lightweight tag records no tagger date
— when v0.17.0 was laid at the wrong commit, the tag itself could not even say when. And the
closing merge commit, never the section-cut commit: v0.17.0 was tagged mid-stack, so the
published tag lacked most of what its own section described. Without a tag at all, "which
versions actually shipped" is answerable only from memory: 0.11.1, 0.12.0, 0.13.0 and 0.13.1
all shipped untagged and were tagged retroactively, at the release commit on main.
`tests/test_release_flow.py` asserts the rule from 0.4.0 (the first public release — 0.2.0, 0.2.1
and 0.3.0 are pre-publication history squashed into that commit, so there is nothing to tag) and
exempts the newest CHANGELOG heading, which is tagged when its release merges rather than when its
section is written; it also asserts the annotation (from v0.18.0) and that a tagged section's
entry set never changes after its tag exists — every SemVer tag, with the known historical
edits exempted by name in the test. Railform's release check (`release.since = "v0.22.0"` in
`railform.toml`, run by `.github/workflows/railform-tag-watch.yml` on a tag push and daily) judges
the tags from v0.22.0 on: annotated, and on the merge commit of the pull request that released it,
whose `release:` commit touches only release metadata (the version sites, `CHANGELOG.md`,
`pyproject.toml` and `uv.lock`). keel's own `tag-watch.yml` still checks that every released
version is tagged.

Between releases, merged changes are recorded under a single `## [Unreleased]` heading at the
top of `CHANGELOG.md`, which moves no version site. A release bumps **nine version sites**, in
one commit with the `## [x.y.z]` CHANGELOG heading (the `[Unreleased]` heading renamed, or a new
heading inserted above the previous one, never replacing it). Run
`uvx --from git+https://github.com/grimaldost/railform@<pin> railform version-sites --bump x.y.z`
(the `<pin>` is the commit `ci.yml` names): it writes every site from `[version].sites` in
`railform.toml`, the registry that CI's `railform version-sites` check reads too, so the bump and
the gate cannot hold different lists. Eight sites are in that registry — `.claude-plugin/plugin.json`,
`pyproject.toml`, `src/keel/__init__.py`, the newest `CHANGELOG.md` heading,
`agents/pre-mortem-review.md` (the agent identity line), `src/keel/templates/spec-template.md`
and `src/keel/templates/core/spec-template.md` (the header `- **Kit:**` stamps), and
`skills/apply-method/SKILL.md`. The core template's stamp is also coupled to the full template's
by `tests/test_core_variants.py` (every core line appears, in order, in the body it was cut from),
where a stale stamp fails as a strict-subset error whose message says nothing about versions; it
is not a consumer-facing site, since `keel init` cannot reach the `core/` subdirectory.

The bump writes seven of the eight registry sites and reports the eighth: the newest CHANGELOG
heading arrives with its own section, so rewriting its number would rename the previous release,
and the bump fails with `mismatch` naming that heading until its author has written it. The ninth
site, `uv.lock`, is not in the registry and the bump knows nothing of it — regenerate it with
`uv lock` after `pyproject.toml` moves, and CI's `uv lock --check` reds a stale committed lock.

## Quality gates (Definition of Done)

```bash
uv run ruff format --check .
uv run ruff check .
uv run ty check src
uv run pytest
```

All green before merge, and run them **unpiped** — a pipe (`| tail -1`) substitutes the filter's
exit status for the gate's, so a red gate reads green. keel holds itself to the gates it preaches.

CI runs them through [railform](https://github.com/grimaldost/railform), pinned by commit in
`.github/workflows/ci.yml`: the `railform` job calls railform's reusable workflow, which runs
`uv lock --check`, the sync and these four gates on Ubuntu and Windows under Python 3.11 and 3.14,
plus the commit lane, the hook checks and zizmor. `railform.toml` holds the frame it reads, and
the caller-level `gate` job is the one required status. `railform adopt --pin <sha>` is the one way
to move the pin: it rewrites every reference at once, and `railform adopt --check` fails when they
differ.

Arm the commit-time hooks once per clone (worktrees share the clone's configuration), with the
commit `ci.yml` pins:

```bash
uvx --from git+https://github.com/grimaldost/railform@<pin> railform arm
```

That sets `core.hooksPath` to `.githooks`, the tracked wrappers `railform adopt` writes. Each runs
one stage of `.pre-commit-config.yaml` through `uv run --frozen python -m pre_commit hook-impl`:
`pre-commit` runs the first three gates, the hygiene hooks, the wrapper check and the
private-reference check; `commit-msg` holds the subject to Conventional Commits (the types include
`release`) and rejects AI-attribution trailers; `pre-push` runs only the branch-name check, since
every hygiene hook is limited to the `pre-commit` stage.

Branch names follow railform's default pattern: a lowercase category, a slash and a slug (for
example `ci/adopt-railform`), with `dependabot/**` allowed. A GitHub web-edit branch such as
`<user>-patch-1` has no category, so it turns `gate` red; rename it before opening the pull request.

`pre-commit install` is deliberately **not** the instruction: it
writes a hook that invokes the `pre-commit` console script, and an application-control policy on
at least one machine this repo is developed on blocks that shim while running git-invoked hooks
fine — so the shim form would leave the claim below as untrue as no hook at all.

### Enforcement status (the table the spec template asks of a spec)

The spec template carries an Enforcement-status table, and this repo keeps one of its own. A10,
which failed a spec whose prose claimed an invariant "enforced" against a row marked planned or
absent, was retired on 2026-10-19; the table stays as the statement of what is enforced and what
is not:

| Invariant | Status | Gate/mechanism |
|---|---|---|
| The four DoD gates hold before a merge | enforced | `.github/workflows/ci.yml`'s `railform` job (railform's reusable workflow at the pin), every PR, on two OSes; `gate` is the required status |
| ruff-format, ruff and `ty check src` hold before a commit lands | enforced | `.githooks/pre-commit` + `.pre-commit-config.yaml`, once the clone is armed — a clone that skips that one command is covered by CI only |
| `uv run pytest` before a commit | review-only | CI's by choice: the one gate whose cost belongs on a push. Run it yourself before you push |
| The pre-mortem directives have one home | enforced | `tests/test_premortem_agent.py` (ADR-0017) |
| Commit subjects are conventional and carry no AI-attribution trailer | enforced | railform's `railform-commit-msg` hook through `.githooks/commit-msg`, once the clone is armed, and its `commit-lane` CI job over every commit and the PR text |
| Branch names are a lowercase category, a slash and a slug (`dependabot/**` allowed) | enforced | railform's `railform-branch-name` hook through `.githooks/pre-push`, once the clone is armed, and the `commit-lane` CI job |
| No home-directory path lands in a tracked file | enforced | railform's `railform-private-refs` hook through `.githooks/pre-commit`, once the clone is armed, and the `checks` job in CI |
| Private names do not land in a tracked file | absent | not a project gate here: that check takes an environment's egress hook, which railform does not ship |
| The hook wrappers match what `railform adopt` renders, and the adopted parts have not drifted | enforced | railform's `railform-hooks-check` hook through `.githooks/pre-commit`, once the clone is armed, and the `hooks` job in CI |
| The five capped bodies stay within budget | enforced | `tests/test_body_budgets.py` |
| A shipped-kit change carries a CHANGELOG entry, a release heading moves the version forward, and a contract-surface change wants the `(consumer-affecting)` marker (advisory) | enforced; the marker is advisory | railform's changelog gate, the `changelog` job of the `railform` job in CI, on every PR (rows in `railform.toml`) |
| The eight version sites agree | enforced | `railform version-sites`, in the `checks` job on every leg; `tests/test_plugin_manifest.py` checks that the two structured patterns read the field their parser reads |
| A release tag is annotated and sits on its release PR's merge commit (from v0.22.0) | enforced | railform's release check, through `.github/workflows/railform-tag-watch.yml` on a tag push and daily |
| Every released version carries a tag — annotated from v0.18.0, its section locked once tagged | enforced | `tests/test_release_flow.py`; the `railform` job's `checks` checks out full history and tags (`ci.setup.fetch_depth = 0` in `railform.toml`) so the assertions run on every PR, and the skip protects only a genuinely tagless clone |
| The generated series' review is recorded before execution (`keel decompose-check`) | available, operator-run | `keel decompose-check` (D1-D3), tested in `tests/test_decompose_check.py` with its own positive-control corpus — the Decompose phase's exit gate, run at the 3→4 boundary by the operator or the orchestrator, not by this repo's CI (which has no series to review) |
| All method-binding slots filled (`keel bind-check`) | available, operator-run | `keel bind-check` (ADR-0018), tested in `tests/test_bindings.py` — a CLI gate run at phase start, not wired into this repo's CI |
| Wave cost drift (`keel budget-drift`) | absent | a documented stub that exits 2; its disposition is removal, sequenced behind a bound orchestrator's live measurement window (backlog KEEL-B30) |
| An edit-time invariant hook | absent | consciously unbound (`docs/method-bindings.md`); the plugin's one hook runs at session start and checks no edit |
