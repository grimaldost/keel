# CLI reference

Run via `uvx --from <repo> keel <command>` or, installed, `keel <command>` — or
`python -P -m keel <command>` where an application-control policy blocks the
console-script executable (`-P`, or Python looks for modules in the current folder first).

| Command | Purpose | Exit codes | Status |
|---|---|---|---|
| `keel check-ready <spec> [--structure-only]` | Definition-of-Ready gate (Part A + pre-mortem cert); `--structure-only` runs Part A only, for the author loop. The spec's fenced text is masked, but the mask does not follow every fence (KEEL-B62): a sample may still be read, and text below one hidden, a second `Verdict:` included, and the gate can then pass. The requirements register is read with its fenced text. Both exit paths end with one summary line — `keel <version> — N checks applicable, M fired` — so a verdict names the copy that produced it and a vacuous run does not read as a thorough one. When the local gate ledger records a newer keel than the running copy, one extra line `WARN: keel <newest> has run on this machine; this is keel <running> — upgrade (uv tool upgrade keel; for a git install pinned at a tag, uv tool install --force "git+https://github.com/grimaldost/keel@v<newest>") or run the plugin's copy` prints first; it is not a check, has no letter, and never changes the exit code. Before the verdict it also judges the vocabulary block: on the spec's walk (its folder up to the git top level; outside git, up to the first folder holding an instruction file) it finds the nearest folder whose `AGENTS.md` or `CLAUDE.md` carries keel's vocabulary block, resolves the vocabulary there as `keel vocabulary --write` does, and judges every instruction file present in that folder. One whose block digest differs from the resolved one prints `WARN: the vocabulary block in <file> is stale (block <a>, resolved <b>) — run keel vocabulary --write`, and one without a block prints `WARN: the vocabulary block in <file> is missing (resolved <b>) — run keel vocabulary --write`; a current file prints nothing. It stays silent when no block is found, when the project is not bound, and when no project file applies and no user-level file is present (`KEEL_VOCABULARY=off` included), since such a machine cannot judge a block that depends on a user-level file; the last two are decided before any instruction file is read; a project's own noun list is judged on any machine. A fault on this path (a malformed vocabulary file, an unreadable or undecodable instruction file) prints one line instead, `WARN: the vocabulary block could not be judged — <defect>`, naming the file. The user-level file applies to the whole machine: on a machine that has one, a repository that never adopted the vocabulary prints that line on every run while an instruction file on the spec's walk is not valid UTF-8. Like the upgrade line, it has no check letter, is not written to the ledger, and never changes the exit code | 0 pass, 1 fail, 2 not-runnable | **real** |
| `keel decompose-check <spec>` | Decompose exit gate (the 3→4 boundary): a review of the generated series by a fresh reviewer is recorded before anything runs it. Reads the `### Series review` block inside `## Pre-mortem certification` and the header's declarations, with fenced text masked, but the mask does not follow every fence (KEEL-B62): a sample declaration or record may still be read, and text below a fence hidden — D1 the record (a reviewer other than the one who certified the spec, compared with the certification's `Reviewer:` ignoring case, spacing, emphasis, backticks and a final note that the reviewer is no author; a terminal verdict; a saved artifact of its own, since the SERIES pass is a separate dispatch: D1 fails when `Series artifact:` and the certification's `Certification artifact:` name the same file; a certification that names no artifact cannot be compared and passes, but not when both records name the bundled `pre-mortem-review` agent: it may read both, in two dispatches, and the certification then has to name a saved pass, a file with a `PREMORTEM-VERDICT:` line), D2 the artifact's agreement — which is B1/B2's shape one boundary later, over the artifact the DoR gate structurally cannot see — and D3 the recorded run of the series' checks on the base (`- **Base gate run:** <path>`, a file that must exist, repo-root-relative; the gate checks that it exists and does not parse it). D2 and D3 read only a recorded review: with none, D1 owns the absence. A spec declaring `Kind: single-change` or `Phases: … (Decompose: skipped)` has no series to review: the gate passes with no applicable check, which reads as `n/a` and not as a clean run | 0 pass, 1 fail, 2 not-runnable | **real** |
| `keel spec-hash <spec>` | Print the canonical certification hash (the spec minus its certification section and its header `Status:` line — an `## Amendment` section is NOT removed, so an amendment still moves the hash; `spec-template.md` holds the amendment's form, at the end of its certification section; B2 recomputes without it to tell an addition from an edit, W7; when the body did change and an `## Amendment`, or the latest `### Amendment review` subsection of the certification, carries a `- **Edits sections:** §N, …` line, W5 names that declared edit, and says it is recorded, not verified) — what a saved pre-mortem artifact records as `Spec-hash:` (B2) | 0 ok, 2 not-runnable | **real** |
| `keel check-anchors <spec>...` | Report each spec's stale anchors, read-only, for a project's CI to bind. It prints each A6, A11, A12, W3, W6 and W12 finding of `keel check-ready --structure-only` on the same spec, taken from that gate's own run, so the masking of fenced examples, the fold ledger and waived anchors, and the resolution of `../` siblings from a linked worktree (W12), are the same; it reports no R1 or other finding that is not an anchor's. An error prints as `<spec>: <check> <coordinate>: <message>` and a warning (W3, W6, W12) as `<spec>: <check>: <message>`, its coordinate inside the message. A spec with none prints `<spec>: no anchor findings`, and the last line counts them as `keel <version> — N of M specs read, K anchor findings`, with `, U unreadable` appended when a spec could not be read. It does not run B1, so an uncertified spec reads like a certified one, and it writes no gate-ledger line. Every spec is read even when an earlier one cannot be. Bind it in CI to see anchors rot; bind `keel check-ready` on changed specs to block on them | 0 every spec read, findings or not; 2 a spec was not found or is not UTF-8 text | **real** |
| `keel save-premortem <spec> <source> --as <path>` | Save a pre-mortem pass as B2's artifact: writes `<path>` as `Spec-hash: <keel spec-hash of spec>`, one blank line, then the pass byte for byte with CRLF turned to LF and nothing else changed. `<source>` is a subagent transcript (a `.jsonl` file, whose pass is the `message` of the input of its last `SubagentHandback` tool_use block), a file holding the returned message, or `-` for stdin; prefer the transcript or a file, since a Windows PowerShell pipe re-encodes stdin unless `$OutputEncoding` is UTF-8. The source is read as bytes and decoded as UTF-8, and the file is written as UTF-8 with LF. A `<path>` with no folder part names a file beside the spec; one with a folder part, `./<name>` included, resolves from the current folder. Every message that names the target gives its absolute path. It refuses, writing nothing, when `<path>` exists, when the pass's first line does not contain `<path>`'s file name (the save path the pass names, SW12), or when a transcript holds no `SubagentHandback` | 0 saved, 1 refused, 2 not-runnable (an unreadable spec or source, a source that is not UTF-8) | **real** |
| `keel save-reading <page> <source>` | Save a design reader's report beside its page, as `<page-stem>.reading.md` for the first reading and `<page-stem>.reading-r<N>.md` for reading N. The number is one more than the highest one saved, up to 999. The file is `Parts-hash: <sha256>`, `Answers: <sha256>` and `Page-hash: <sha256>`, the page's three hashes ("The design page", below), one blank line, then the report verbatim with CRLF turned to LF. `<source>` is a subagent transcript (`.jsonl`), a file holding the returned message, or `-` for stdin, read as `keel save-premortem` reads it. Refused, with nothing written: a report whose last non-empty line is not `DESIGN-READING: <n> findings` (or `1 finding`), whose count is not that of its numbered findings (the lines that begin with `R1. `, `R2. `, each number once), whose text is already saved for the page (one with no finding is saved again when the latest reading carries other hashes than the page has now: the first two, for a reading saved without `Page-hash:`), or that cannot be written as UTF-8; a page that lacks a table or a list that the hash covers; and a page whose "Reading" already has a row with the number the report would get | 0 saved, 1 refused, 2 the page or the source cannot be read, or the file cannot be written | **real** |
| `keel check-design <page>` | Check the form of a design page against P1-P6, together with its saved readings. Prints one line per violation (the id, the place, what to do), then `words: <n>` and any `WARN:` line; on a page that passes, then a `note:` line when the text changed after the latest reading, the filled rows of "Answers", and last the lines that say whether the owner is needed. What each rule asserts is in "The design page", below | 0 the page passes, 1 violations, 2 the page cannot be read | **real** |
| `keel re-anchor <spec> [--check] [--body] [--by-content <git-ref>]` | Repoint drifted anchors from the snippets that identify them. The fold ledger by default — it sits inside the span `spec-hash` removes, so the repair cannot invalidate the certification it serves; a line counts as ledger only when the file's own text and the text with fences masked both say so, and it is visible in the latter, and a row skipped for that reason is not reported (KEEL-B64); `--body` also rewrites prose anchors and says that the hash moves, and is refused on a spec that carries a recorded certification (CERTIFIED or CONDITIONAL-CERTIFY), read on the file's own text or with fences masked (both can miss it: KEEL-B64): drift after certification goes through an `## Amendment`. A weak snippet off its claimed line, a range anchor, or a snippet on no line is reported and left alone. `--by-content <git-ref>` repairs from the tree instead of the snippet: it reads the line each anchor cited AS OF that ref and repoints to where that content sits now, so the snippet-less (and unbackticked) row the template emits is repairable, and a range moves both ends. A line inside a hunk changed or deleted since the ref is reported, never guessed at, and so is a run that cannot read the ref at all: outside a git repository, with a ref that names no commit, or with no runnable git, each row says which | 0 ok, 2 refused or not runnable | **real** |
| `keel new-spec <target> [--force]` | Stamp `spec-template.md` to a new spec path (the author on-ramp) | 0 ok, 2 exists | **real** |
| `keel gate-health [--since] [--repo]` | Read back the local hit-rate ledger: per check, applicable runs / candidates, distinct revisions and repos with an opportunity / distinct revisions it fired on / causes / fire rate (revisions fired on over revisions with an opportunity), split by author-loop vs full-gate runs. Rows keel's own test suite wrote are left out and counted | 0 | **real** |
| `keel show <name> [--list]` | Print a body from the serving kit — `checks` (the Part-A reference block), `directive` (the dispatched pre-mortem prompt), or any template by stem. A projection read at run time, never a copy, so it cannot drift from the shipped file | 0 ok, 2 unknown name | **real** |
| `keel vocabulary [PATH] [--json] [--write] [--check] [--file FILE]…` | Print the work-unit vocabulary that applies to `PATH` (default: the current directory), resolved in three layers — keel's own nouns, a user-level file (`KEEL_VOCABULARY`, else the XDG config folder) whose additions apply only when an instruction file on the directory's walk carries keel's vocabulary block, and a project `.keel/vocabulary.toml` at the git top level that replaces both or declares the project not bound. Prints the resolved path, each layer with its source (keel's version, or the file's path and schema), the scope, each noun with its layer, axis, senses (each with its glossary phrase) and any reading and definition, the allowed terms, the rule, the retired nouns with their replacements, the notes, and the 64-hex digest — or `not bound — <reason>` in place of the nouns and digest. `--json` prints the same as one object with the keys `path`, `in_scope`, `layers`, `nouns`, `allowed`, `rule`, `retired`, `notes`, `not_bound` and `digest`. `--write` resolves with scope assumed and writes the vocabulary block — `<!-- keel:vocabulary begin digest=<first 12 hex> -->`, a line of the noun names, the rule, a line naming `keel vocabulary`, `<!-- keel:vocabulary end -->` — into the root's `AGENTS.md` and, when one exists, its `CLAUDE.md`; the root is `PATH`'s git top level, else `PATH` itself, never the current directory. `AGENTS.md` is created when absent, and the command says so (unlike `keel init`, which never creates one: `--write` is an explicit request to place the block). An existing block is replaced in place, every byte outside it kept and the file's newline style (CRLF or LF) kept; a file without one gets it appended after a blank line. It refuses, changing nothing, a file whose first five lines, the block's own lines left out, say `GENERATED` or `do not hand-edit` (put the block in that file's generator), a file with a malformed block (two begin markers, a begin marker without an end, or a begin marker whose digest is not 12 lowercase hex digits), a file it cannot write (a read-only file, or a new one in a folder it cannot write), and a not-bound project, naming its reason; a write that still fails puts back the files already written and exits 2. `--check` resolves the same way and judges each file's block digest against the resolved one, printing both when they differ, and for a malformed block the repair (leave exactly one begin and one end marker, or remove both); on a not-bound project it prints `not bound — <reason>`, as there is nothing to judge. It judges against the vocabulary as resolved on this machine, so it is no CI gate for a block that depends on a user-level file. `--file FILE`, repeatable, names the files `--write` or `--check` uses instead of `AGENTS.md` and `CLAUDE.md` (a relative one against the current directory); `--write` with `--check`, `--json` with either, and `--file` without either are usage errors | Print and `--json`: 0 resolved, a not-bound project included; 2 a malformed vocabulary file, an unreadable instruction file, or a PATH that is not a directory. `--write`: 0 written or unchanged; 2 refused, changing nothing (a generated file, a malformed block, a file that cannot be written, an unreadable or undecodable instruction file, a `--file` whose folder does not exist, a not-bound project, a malformed vocabulary file, a PATH that is not a directory). `--check`: 0 every file current, a not-bound project included; 1 a file absent, without a block, with a stale one, or with a malformed one (two begin markers, a begin marker without an end, or a digest that is not 12 lowercase hex digits); 2 a malformed vocabulary file, an unreadable or undecodable instruction file, a `--file` whose folder does not exist, or a PATH that is not a directory. Usage errors, each 2: `--write` with `--check`, `--json` with either, `--file` without either | **real** |
| `keel status [PROGRAM] [--all]` | Show from the work register what runs, what waits for the owner, what he decided and what changed. With `PROGRAM` (its prefix, such as `PARSE`), renders the program's status page, writes it as `STATUS.md` in the program's folder by one replace, prints it, and ends with one reference line: the program, the path of the page and the command that prints a code in full. The page is rendered again, up to five times, when the folder changed meanwhile, and a replace that another program refuses is tried again for up to two seconds; a page that still may be behind is one `WARN:` line on standard error and changes no exit code. `--all` prints the long form and writes nothing: every open decision in full, every answered one, every change, every series with its state, and every code and term. With no `PROGRAM`, prints one line for each program with the count of its problems when it has any, and its open and returned decisions and its quiet series under it, and names the idle programs, none of which has a problem, in the last line. Where the register is, its rules and the parts of the page: [work-register](work-register.md) | 0 ok, 2 not-runnable (`--all` without a program; the register is off, its location cannot be used (a relative path, a per-machine file that is refused), its root or the program is missing; the rules file is refused; a folder cannot be read) | **real** |
| `keel legend [CODE]... [--for FILE]` | Say what codes of the work register stand for. With codes (`PARSE-S2`, `PARSE-D3`, the prefix of a program, or a label that has a `term` entry, looked for in every program), prints each in full whatever its state, with the id of each entry shown, and ends with the reference line of each program shown. With `--for`, reads a text in UTF-8 from a file, or from standard input for `-`, and prints one line for each code it cites: the code, its name and how it stands; the codes the register does not hold come apart, and the last line says which codes were looked for. How a code is found in a text: [work-register](work-register.md#the-legend) | 0 ok; 1 the register does not hold one of the codes, or its entry cannot be read, which are told apart; 2 not-runnable (no code and no `--for`, or both; the register is off, its location cannot be used (a relative path, a per-machine file that is refused) or its root is missing; the rules file is refused; a folder cannot be read; the text cannot be read or is not UTF-8) | **real** |
| `keel init <target> [--force]` | Copy the full template kit into a project, then point the project's `AGENTS.md` at it. The project root is the git top level of `<target>`, else the current directory (only when `<target>` is inside it). When the root has an `AGENTS.md` that does not already carry it, init appends one line naming the method and the bindings file relative to that root — `This project applies the keel method; its bindings are in docs/method/method-bindings.md.` for `keel init docs/method` — and prints what it did; with no `AGENTS.md` it creates none and says so. The step also runs when the copy refuses because the kit already exists, so a second run leaves `AGENTS.md` as it was. The pointer is written only when the bindings file exists in `<target>`; otherwise, as after a copy refused by another existing file, no pointer is written and init says so | 0 ok, 2 exists | **real** |
| `keel bind-check <bindings>` | Every portability slot in a method-bindings sheet is bound to something concrete. The binding column is resolved by HEADER (`This project` when the table has one, else the last column), and `not bound — <reason>` WARNs rather than fails — a named deferral is a decision, a blank is a gap (ADR-0018) | 0 ok, 1 unbound, 2 no sheet | **real** |
| `keel survey <dir>` | Sweep a design directory: which spec-shaped documents carry no certification? Spec-shaped means a numbered-sections or PR-manifest heading; triage docs, ADR drafts, pre-mortem artifacts and registers are listed and never counted | 0 ok, 1 an uncertified spec, 2 not a directory | **real** |
| `keel record <program> <kind> --from <file> [--by <text>]` | Write one entry of a program's work register ([its description](work-register.md)). `<file>` is a JSON object with the fields of the kind, in UTF-8, or `-` for standard input; the command adds the id, the code and the text of a chosen option. It renders the program's status page as `keel status` does. Then it prints the id, the code, the path of the entry and, for a chosen answer, the text of the option, prints a decision (also one a correction rewrote) as the page has it in full, and ends with the reference line; a page that could not be refreshed is one `WARN:` line on standard error with the entry's id | 0 the entry is in place; 1 the entry is refused and nothing is written; 2 the command cannot run (the register is off or missing, its location cannot be used (a relative path, a per-machine file that is refused), the rules file is refused, the program is not open, its folder cannot be read, one of its entry files cannot be opened or has a name that holds the last time there is, the kind is unknown, the input cannot be read or is not a JSON object in UTF-8, the entry could not be put in place) | **real** |
| `keel budget-drift <series> <actuals>` | Wave cost drift past threshold | 0 / 1 / 2 | stub |
| `keel --version` | Print the installed keel version and exit | 0 | **real** |

`keel record`, `keel status` and `keel legend` say on standard error, in one `WARN:` line for each
program with problems, how many its register has and that `keel status PROGRAM` lists them. The line
changes no exit code.

`check-ready` exit 2 (not-runnable) covers a missing path, a directory (use `keel survey` for
a directory) and an undecodable (non-UTF-8) spec — distinct from exit 1, which means the spec
has real violations.

An anchor that leaves the repository (`../sibling/path.py:12`) resolves normally when the
sibling is checked out beside this repo. When it is not, it FAILS rather than falling back to
the basename search: expanding it would repoint the citation at an unrelated in-repo file of
the same name and warn that the expansion is unique, which reads as resolved.

From a linked worktree (for example `.claude/worktrees/NAME` under the main checkout), a `../`
path that does not resolve from the worktree's toplevel is tried again from the main worktree,
where the siblings sit; when it resolves there, W12 warns, naming the path and the main
worktree's own path, and the line and any snippet are still verified against that file. The
linked worktree is read from files (the `.git` file's `gitdir:` and the `commondir` that
directory holds), with no git call; a submodule or an unreadable gitdir resolves as before. The
retry reaches A5's concept rows and the anchors of A6, A11 and A12 only; A9's references and
the paths B2, A13, A15 and W11 read keep the toplevel, and a sibling missing beside the main
worktree too still fails.

## The design page

`keel check-design` checks the form of a page written from `design-page.md`. Whether the design is
good is for its reader and its owner.

| Id | What it asserts |
|---|---|
| P1 | The eight headings of the template are there, each with text, and nothing on the page is still to be written. "Answers" may be empty, and so may "Reading" when every saved reading has 0 findings |
| P2 | The parts table has a row, every cell is filled, and the last cell begins with `yes`, `no` or `not published` |
| P3 | Each row of "What changes or goes away" has its four cells filled; the third begins with `yes` or `no`; the fourth holds a question or `none:` and a reason, and `none:` is refused where the third is `no`. No question stands in two rows. A table with no row has `Nothing in use changes.` under it, alone on its line, emphasis aside. `Current version read:` names a path or, when the table has no row, says `none:` and a reason of three words or more |
| P4 | "What else is the owner's" has its four rows, each with a question or `none:` and a reason, and no question in two of them; the last may not be `none:` when a part answers `no` in the parts table |
| P5 | There are two options or more, each with every cell filled, exactly one is `(recommended)`, and an answered `Option` row begins with that option's name, in any case; where several names fit, the longest counts |
| P6 | A reading is saved, each finding of every saved reading has its row in "Reading", and the page has not changed since the latest one |

How a page is read:

- Headings, column headers and labels are the template's, word for word; a curly apostrophe counts
  as a straight one. A fixed word counts at the start of its cell, in any case. Emphasis, code marks
  and curly apostrophes or quotation marks make no difference to a column header, to a fixed word,
  to a question and its answer, to two questions, or to an option and its name, which may also stand
  in quotation marks.
- P1 looks for what is still to be written in the title and in every section but "Answers", outside
  code. It refuses `TBD`, `FIXME`, `???` and `TODO` where A3 refuses them in a spec, and text in
  angle brackets that is neither an HTML tag nor a web or mail address.
- Each line of a table begins with a pipe, with no blank line and no comment above it. In the six
  sections that hold a table, any other line with a pipe or with `<table` is a violation of the
  section's rule (P5 for "Answers"), unless the pipe is written `\|` or stands in code. So is a line
  with no pipe directly under a table, since GitHub shows it as a row. Lines that follow each other
  are one violation, with the number of the first. A code span counts on one line only.
- A table of another kind goes in "Problem" or "How we will know", or in one of the two lists under
  the parts table, where it needs a header and a line of dashes. A table with the header of one of
  the six sections is a violation of that section's rule wherever else it stands.
- A cell with nothing or a dash alone is empty. A comment, an HTML tag other than `<img>`, text in
  angle brackets and `&nbsp;` are not text: a cell, a reason or a section with nothing else is empty
  too. In "What changes or goes away" an empty cell in any column is a P3. A row has one cell for
  each column, also in "Reading" and "Answers", where a cell may be empty. A pipe inside a cell is
  written `\|`, in code too: GitHub ends the cell at any other.
- A cell of a question column that begins with `none:` is a reason, never a question, whatever
  follows. The reason has three words or more, in both tables; each letter of a script that writes
  no spaces between words counts as one. Any other cell with a question mark, `？` and `؟` included,
  is a question. The same question once in each table is one question.
- A question mark where the owner is not asked gives a `WARN:` line: one for each row that has it in
  another cell of the parts, changes, owner's or options table, in a cell that begins with `none:`
  or in "What was done" of "Reading"; one for each of the two lists under the parts table; and one
  for the text in no table of "What changes or goes away", and of "What else is the owner's". One in
  code gives none, nor does one inside a web address.
- HTML comments are not read: a section that holds only a comment is empty. Text in a code block
  fills a section, and no heading, table or mark is read from it. In a list item, a block stands as
  far in as the item's text, or up to three columns more, and ends with the item. A block that
  nothing closes hides what is below it. When that is a heading of the template that stands nowhere
  else, one P1 names the line on which the block opens, and the heading is not reported as missing;
  when it is not, a `WARN:` line names it.
- Two contradictions give a `WARN:` line: `Nothing in use changes.` under a table that has rows, and
  a cell of the last column of the parts table, or of "Does the replacement work today?", that says
  both `yes` and `no`. That is a cell that begins with one of the two, joined by `and`, `or` or `/`
  to the other, and ends there or goes on with punctuation: `yes, no change needed` is not one.
- GitHub shows two things in another way than they are read here, in the tables of the six sections
  and of the two lists, and each gives a `WARN:` line: a table whose line of dashes does not have
  the header's count of cells is no table there, and a pipe in a comment ends the cell unless it is
  written `\|`. The cells of the header and of the line of dashes are counted with the comments in
  them, so a comment after the last border of either breaks the table; after the last border of a
  row GitHub drops it, and there is no warning.
- In "Reading", the cell "Finding" holds the finding's number alone, `R1`. `folded` needs no reason;
  `refused:` needs one, of any length. A `WARN:` line names the findings of the latest reading that
  are `folded` on a page whose text is as that reader read it: make the change, or write `refused:`
  and the reason. When the change was made in another file, name that file in "What was done": a row
  with a word that ends in a file extension, or with a code span that has one or a `/`, is not in
  the warning.
- What is missing is one violation, of the rule that owns it. A missing or empty section is P1, and
  the rule that reads it stays silent; a table with another header is its own rule's (P5 for
  "Answers"). A missing table leaves the page with no hash, and P6 says nothing of that. A list
  missing under the parts table ("Values shipped" or "Earlier decisions on where these parts live")
  has no other rule, so P6 names it and gives the form of its label, `- **Values shipped:** ...`. A
  heading with the name of the list makes no list.

What it does not see: a loss written as prose, in code, or in a table of another form outside the
six sections. That is for the reader and the owner to see. The path after `Current version read:` is
a proof of form: the check does not open it. Nor does it judge what an answer says, which it only
shows; or whether what changed after the reading is what a finding marked `folded` asked for.

**The hash** covers the rows of the parts table, of "What changes or goes away" and of "What else is
the owner's", the two lists under the parts table, and the name of the recommended option. A list
runs to the next label, the parts table or the next heading, with its paragraphs, code blocks and
tables. A change to any of this after the only reading is a P6: send the page to a fresh reader.
When two readings or more are saved it is a `WARN:` line instead, to put in the message to the owner
or in the session's report, unless an answer was written or changed since the latest one.

**The hash of the text**, `Page-hash:` in a saved reading, covers the whole page but its comments,
"Reading" and "Answers", with each run of white space as one space and with no regard to the length,
the colons or the spaces of a line of dashes. When it changed after the latest
reading and the one above, `Parts-hash:`, did not, as after a change to the steps, to the number
that accepts the result, or to what an option gains and loses, a page that passes gives one line:

`note: reading 1 saw another text of this page, with the same parts, changes, questions and recommended option; no other reading is needed.`

It has the number of that reading, it is no warning, and `keel check-ready` does not pass it on. A
reading saved before this hash existed still counts, and gives neither this line nor the warning on
`folded`. One whose `Page-hash:` line is damaged counts as such a reading, and a `WARN:` line names
it.

**Saving a reading.** Save the report before you touch the page, and only then write its rows: the
hash is that of the page as it stands at the save. The command refuses a page that already has the
rows. An edit made before the save that wrote no row is not seen, so saving first is yours to do.
A reading whose file is gone gives a `WARN:` line, when a higher number is saved or "Reading" has
rows for it. So does a reading with the words of an earlier one, which two readers who found nothing
may both write: make sure that it is not the same report saved again.

**Who decides.** On a page that passes, each row of "Answers" with an answer and a date is shown, in
order, as `answer: <question> -> <answer> (<date>)`: a no, or an option named to be refused, is for
whoever reads it to see. The last lines are then one of these, and the exit code is 0 for all three:

- `owner: yes`, then everything that is missing, one per line: each question with no answer, in the
  order of the page, and `Option` when that row has no answer, also when the questions are still open;
- `owner: answered`, when every question and the `Option` row are answered;
- `owner: no`, when the page holds no question.

A row of "Answers" counts when its answer is written and its date has a digit, and matches its
question by the text, so a changed question needs a new answer. A date written without a digit gives
a `WARN:` line. So do two filled rows for the same question, or for `Option`. So does an answer in a
row that is not `Option` and matches no question of the page, while a question or the `Option` row
has no answer that counts; with nothing missing, the row is the record of an earlier question. An
`Option` answer whose date is empty or has no digit is still missing, and P5 does not read it. With a
date that counts, P5 refuses an answer that names no option, and lists the names.

**Length.** `words: <n>` counts the words of the page without its comments, "Reading" and "Answers".
A word is a run of characters with no white space in it, so the marks of a table count: `|` and
`|---|---|` are one word each. Above 1,500, a `WARN:` line asks for a shorter page.

**From a spec.** A spec names its page in the header, `- **Design:** <path>`, with the path from the
root of the repository: the first word of the value or, when the value begins with a code span, the
whole span, spaces included. The value goes on over the indented lines right below it, up to a list
item. What points inside the page (`#heading`, `:12`, `:12-20`) is dropped.
`keel check-ready` then runs the same checks and reports each violation as A15, with the P id in the
text. A15 also fires for a page that cannot be read, and for one that still says `owner: yes`. It
passes on the page's warnings, except the one about its length. `none`, no field, a web address (a
first word with `://` in it) or a value with no `.md` turns it off. Any other value with `.md` in it,
such as a Markdown link, a path in quotes or `none | docs/design/orders.md`, gives a warning under
A15: no page was read.

A spec has one design page. Another `.md` path after it in the value gives a warning under A15 that
names both, unless it stands in parentheses, as in `page.md (replaces old.md)`, in a comment or in a
web address. The target of a link is such a path. The page itself is not, however its path is
written, nor is a saved reading of it. And the first `Design:` field of the header is the one that
is read, also when it stands in a comment: there it gives a warning, which says to take it out or to
delete it, or only to delete it when a person sees another `Design:` field in the header.

## The gate hit-rate ledger

`keel check-ready` appends one JSONL line per run to a **local** ledger, and `keel gate-health`
reads it back. DoR runs only: `decompose-check` writes no line yet, because the record's `mode` is
a closed enum over the DoR gate's two modes and a third one is a schema bump — so D1-D3 have no
hit-rate to read, and `gate-health` lists the DoR catalogue rather than implying otherwise. It records ids, counts, verdict buckets and hashes — never spec text: the writer
only accepts fields that are ints, bools, closed enums, hex digests or slugs, so a free-text field
is unrepresentable, and the spec is identified by a digest because stems name a project's roadmap.
Nothing is uploaded.

Location, in order: `$KEEL_GATE_LEDGER` → `$XDG_STATE_HOME/keel/gate-ledger.jsonl` →
`~/.keel/gate-ledger.jsonl`. **Set `KEEL_GATE_LEDGER=off` to disable it.** It is user-level rather
than per-repo on purpose: the question a hit-rate answers is how a check behaves across every repo
it runs in, and one repo rarely holds enough specs to answer it.

Each check reports three states, not two — `candidates == 0` means no construct of that shape was
present (**n/a**), `candidates > 0` with no fires means the check looked and found nothing
(**clean**), and only the second is evidence. Writing is fail-open: a full disk or a read-only
home changes what is recorded and never the 0/1/2 exit codes.

`gate-health` reads the field and only the field. A row written by keel 0.21.0 or older whose
repo is a pytest `tmp_path` directory (the test's name cut to 30 characters, then a counter, as in
`test_check_ready_passes_on_rea0`) came from keel's own test suite, before 0.21.0's hermetic
conftest kept the suite out of the real ledger; those rows are left out and their count is
printed, except under `--repo`, which reads the repository it names whole. A revision is a spec's
content (the row's `rev`), counted once however often and from however many directories it ran,
and `candidates` counts once per revision; `repos` counts the directory names runs recorded, so two
worktrees of one repository count twice. These are the units `docs/evidence.md`'s pre-registered
dispositions are written in.

**The hash's scope is pinned per gate MINOR**, exactly as W1's kit-skew semantics are. Changing
what `spec_hash` covers invalidates every `Spec-hash:` already recorded in a saved pre-mortem
artifact, which surfaces as a one-time wave of W5 "certified against an earlier revision"
warnings — expected, not a defect, and a new pass on the current spec clears it. Two records may
name that pass: the certification's `Certification artifact:`, or, except on an operator-accepted
CONDITIONAL-CERTIFY, the `Amendment artifact:` of the latest `### Amendment review`, when the pass
and that review's `Amendment verdict:` are both CERTIFIED, its `Amendment reviewer:` is filled, each
of those three fields is written once, no later subsection titles an amendment review another way or
writes an `Amendment verdict:` line, and that file is not the series review's: one path of each
`Series artifact:` line of the certification is read.
0.14.0 → 0.15.0 is such a change: the header `Status:` line left the hashed span, so that W2's
advice ("update the Status field") stopped invalidating the certification the same run had just
verified.

The one still-stubbed command (`keel budget-drift`) prints an actionable message and exits 2
(ADR-0003); its recorded disposition is removal, sequenced behind a bound orchestrator's live
measurement window (backlog KEEL-B30).

*This table is pinned by `tests/test_cli.py` — every registered command appears here.*
