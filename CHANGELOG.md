# Changelog

All notable changes to keel. Format: Keep a Changelog; versioning: SemVer. An entry that
moves a machine-parsed contract — the gate ledger’s schema, a CLI exit code — carries the
literal marker `(consumer-affecting)`; the changelog gate’s marker arm watches for it.
Tags start at 0.4.0; earlier versions were released before the public history began.

## [0.31.0] - 2027-01-02

### Added

- **A row for other sizes in the bindings sheet** (KEEL-B69). The doctrine and the `apply-method`
  skill send a project that wants other sizes to its bindings, and the sheet had no place for them.
  The row **Sizes** is optional and comes filled with the table as it is: `keel bind-check` passes a
  sheet that leaves it so, and one from before the row. The skill names the row before its table of
  sizes, where a session picks one.
- **Where the page, the spec and their reviews stay when a project's documents may name no other
  tool.** They name keel word for word, and no text said what to do. "Place:" in `design-page.md` now
  does: the line of the project's instructions, else a question to its owner; a local folder that git
  ignores, `docs/design-local/` when the project has none, checked in each tree before a file goes
  there; a copy before a worktree goes; and what the repository gets instead. Both spec templates and
  the bindings sheet point to it, and the Definition of Done lets the files of that folder cite one
  another.
- **Warnings for what a bad design page got past `keel check-design`** (KEEL-B66). Each is a `WARN:`
  line, which `keel check-ready` passes on under A15, and no page that passed fails for it: a finding
  of the latest reading marked `folded` on a page that is as its reader read it, unless the row names
  the file where the change was made; `Nothing in use changes.` under a table with rows; a cell that
  says `yes and no`; two filled rows of "Answers" for one question, or for `Option`; a table whose
  line of dashes does not have the header's count of cells, which GitHub does not show as a table; a
  pipe in a comment inside a cell; a block of code that nothing closes and that hides no heading;
  and a saved reading whose `Page-hash:` line is damaged.
- **`keel check-design` shows the answers** (KEEL-B66). On a page that passes, each filled row of
  "Answers" is printed as `answer: <question> -> <answer> (<date>)`. The last lines, from `owner:`
  on, are the same as before.
- **A saved reading holds a hash of the whole page** (KEEL-B66), `Page-hash:`, on a third line. When
  the text changed after the latest reading and the hash of the parts did not, `keel check-design`
  prints one `note:` line, which says that no other reading is needed. Another form of a line of
  dashes is no change. The readings saved before count as they did. keel 0.30.0 reads the new ones,
  but does not refuse a second copy of their report.
- **Two warnings about the `Design:` field of a spec** (KEEL-B66). A15 warns when the field that is
  read stands in a comment, and when a second `.md` path stands in its value outside parentheses,
  the target of a link included. The page itself in another spelling and its saved readings give
  none. The page that is read is the same as before, and no spec that passed fails for it.

### Changed

- **A block of code that nothing closes is named** (KEEL-B66). Where it hides headings of the design
  page, one P1 of `keel check-design` gives the line on which it opens, in place of one P1 for each
  heading, which said that it was missing.
- **An `Option` answer that names no option is shown the names** (KEEL-B67). The P5 of
  `keel check-design` lists the page's options and says to write the one chosen as its first cell
  has it, or to add to "Options" what the owner chose instead. It said to ask the owner which one it
  was, when the answer was already there and only written in another form.
- **An answer that matches no question of the page gives a warning** (KEEL-B67). While an answer is
  missing, `keel check-design` names each answered row of "Answers" that is neither `Option` nor for
  a question of the page. It says to write the question word for word, or `Option` for the choice,
  and that a question that changed after the answer has to be asked again. Before, the page said
  `owner: yes` and nothing said why the answer did not count. `keel check-ready` passes the warning
  on under A15.
- **The message on a missing list gives its label** (KEEL-B68). When "Values shipped" or "Earlier
  decisions on where these parts live" is missing or empty, `keel check-design` and
  `keel save-reading` show the label to write, as in `- **Values shipped:** ...`. A heading with that
  name still makes no list.
- **typer 0.29.4 to 0.31.0** in the lock. The floor stays at `>=0.29.4`, since keel uses nothing newer,
  and no other package of keel's runtime closure moves.
- **The build backend requirement is `uv_build>=0.14.0,<0.15`** (was `>=0.13.10,<0.14`), which a
  machine that builds keel downloads once.
- **Development tools:** ruff 0.17.6 to 0.17.8 (floor `>=0.17.8`), ty 1.4.0 to 1.5.0, and railform
  0.4.0 to 0.5.0 in CI and in the commit hooks.

### Fixed

- **The session-start hook no longer opens the Python of the folder where the session starts.** With
  `uv run --no-project`, uv still looks for a `.venv` in that folder and above, and opens its Python.
  A repository that came with one ran its own program as the session started. The hook now runs with
  `--directory ${CLAUDE_PLUGIN_ROOT}`. `KEEL_SESSION_START=0` did not prevent it. uv still opens the
  Python of an activated environment (`VIRTUAL_ENV`), and of a `.venv` in a folder above the plugin's.
- **On Windows, a `git.exe` in the folder that keel is called from no longer runs in the place of the
  one on PATH.** Windows looks for a program in the current folder first, and `keel check-ready`,
  `keel init`, `keel re-anchor --by-content` and `keel vocabulary` ask `git` from inside whatever
  repository they are called in. keel now sets `NoDefaultCurrentDirectoryInExePath` before it looks
  for any program, and leaves the empty and relative entries of PATH out. What it opens inherits
  both. Claude Code sets the variable in its own shells; a plain terminal does not.
- **The module form is given as `python -P -m keel`**, in the pages and in the bindings sheet. Without
  `-P`, `python -m` looks for modules in the current folder first, and a `typer.py` in a repository
  ran in the place of the real one. A project that copied the old form adds `-P` to it.
- **D1 knows one reviewer by two spellings, and the agent that reads twice** (consumer-affecting).
  `keel decompose-check` missed the same person in both records when one of them had `(non-author)`
  after the name, which B1's message asked for until 0.28.0: a record that passed because of it now
  fails. And it refused the bundled `pre-mortem-review` agent in both records, though the
  `apply-method` skill sends that agent twice. The agent now passes in both, however it is spelled,
  when the certification names a saved pass of its own and the series review another file. With no
  such file it fails, also where two spellings of the agent used to pass.
- **A pass from `pre-mortem-prompt.md` can be saved.** The prompt asks for the save path on the first
  line, as the bundled agent's text already did. A fresh context that was given the prompt alone
  opened with its findings, and `keel save-premortem` refused the pass. `docs/getting-started.md` and
  the skill say to name that path in the dispatch, and the agent's text gives the name for a series.
- **A table whose header is in bold is read** (KEEL-B68) (consumer-affecting). Emphasis and code
  marks in the header of a table of the design page make no difference. Under its own heading such a
  table was reported as missing, and a page that failed for that alone now passes. Anywhere else on
  the page it is now a violation, as one with a plain header is: in "Problem", "How we will know" or
  a list under the parts table it was passed over in silence, and a page with one there now exits
  with 1.
- **A second reading may have the words of the first** (KEEL-B68) (consumer-affecting).
  `keel save-reading` saves a report with no finding whose text is already saved, and exits with 0,
  when any text of the page changed after its latest reading and that reading holds `Page-hash:`.
  For a reading saved without that line, a part, a change, a question, the recommended option or an
  answer has to have changed. It was refused, with exit 1, as a copy. `keel check-design` then gives
  a warning that names the two readings and says to make sure that another reader wrote the second.
  A report with findings is still refused whenever its text is already saved, and so is any repeated
  text while the page is as its latest reader read it.

## [0.30.0] - 2026-12-29

### Added

- **Three sentences at the start of a main session** (ADR-0022). The plugin ships its first hook,
  in `hooks/`. At `startup`, `clear` and `compact` it adds to the context when to start with the
  `apply-method` skill, that an approved design skips the page, and what needs none of it. The text
  is meant for main sessions. `KEEL_SESSION_START=0` turns it off, and the hook needs `uv`, which
  it runs with `--no-config`, so that what a session's folder pins for `uv` does not stop it. A
  request for design work costs more with this release: `docs/evidence.md` has the counts.
- **The design page and its reader** (ADR-0022). The template `design-page.md` is one page that
  states a design before anyone specifies or builds it, with exact headings and table headers.
  The agent `design-reader` reads it, with `Read`, `Grep` and `Glob`, and returns its findings
  under a `DESIGN-READING:` line. Both bindings sheets gain the row **Design page**, where the
  page is kept, and the guide at the top of the template says where a page goes when no binding
  names a folder. The guide also gives the order from the first check to the rows of "Reading",
  what a `no` in a table asks for and when a changed page is read once more. What the reader
  finds and what it does not is in `docs/evidence.md`.
- **`keel check-design` and `keel save-reading`** (consumer-affecting). The first checks the form of
  a design page against P1-P6, a catalogue of its own: its headings and tables, with no line left
  out that could be a row of one and nothing still to be written; a question or a reason wherever
  something is lost; a real choice of options; and a saved reading whose findings each have their
  row. It warns about a question that stands where the owner is not asked, and about an answer whose
  date has no digit, which does not count. On a page that passes, its last lines say whether the
  owner is needed and which answers are missing. The second saves the reader's report beside the
  page, verbatim, under two hashes, so that a change to a part, a loss, a dependency or a shipped
  value after the last reading is seen; it refuses a page that already has the report's rows. Exit
  codes: 0; 1 for violations or a refused report; 2 when it cannot run.
- **A spec names its design page, and `keel check-ready` holds it to the page's checks: A15**
  (consumer-affecting). Both spec templates gain the header field `- **Design:** none | <path>`.
  When it names a `.md` file, each violation of that page fails the spec under A15 with the page's
  own id in the text, and so do a page that cannot be read and one that waits for the owner's
  answers. A spec whose `Design:` field already names an ordinary Markdown design will fail; `none`
  turns the check off, and writing it in a certified spec changes the hash of the spec, so
  `check-ready` warns that the certified text changed. A `.md` path in another form, such as a
  Markdown link or one after `none |`, gives a warning. A spec with no such field is judged as
  before.

### Changed

- **The size of the work decides how much of the method it gets** (ADR-0022). Doctrine §6 and the
  `apply-method` skill carry one table of three sizes: nothing for a question or a fix whose answer
  is known; the design page and its reader for one pull request that leaves a choice open or changes
  what someone sees or uses today; the page, the spec, its pre-mortem and the series review from two
  pull requests, a shared contract or a chokepoint. It replaces five conditions: the number of pull
  requests goes from five to two, and crossing a boundary and a lifetime beyond a quarter are no
  longer conditions. The condition on a contract is wider: it was "additive-only on a shared
  contract with many consumers", and is a shared format or contract with other consumers. A single
  short artifact is no longer outside the method by rule: a short text that leaves a choice open
  takes the design page. A project that wants other sizes says so in its bindings.
- **The design page is the artifact of phase 1, Decide**, beside the ADR, which is written where
  the trade-offs are not obvious. The phase is left when `keel check-design` passes and does not
  say `owner: yes`. There are still eight phases. The kit's own README puts the page before the
  spec.
- **The `apply-method` skill starts at the design.** Its description speaks of designing a change,
  whether or not anyone names a method. Of the phrases that named it, "apply my method" stays, with
  the quality gates; "my dev method" and "the method" leave. Its body gains the sizes and five
  steps, from settling the purpose to the owner's answer on the page. The thesis, the list of the
  kit's files, the reason for the series review, the list of what an experiment's spec holds and the
  deploy note leave the body for the documents that already hold them. The skill gets a word budget
  of 1,227, its size before this change, in `tests/test_body_budgets.py` and CONTRIBUTING.
  The skill has the pre-mortem saved before its findings are folded, where it said after the last
  fold, and so does `docs/getting-started.md`: a spec whose body changed with the fold gets the
  warning of `check-ready` about an earlier revision, until another pass reads it or the warning is
  accepted.

  Who installed the `keel` command updates it together with the plugin: `keel` 0.29.0 has no
  `check-design`, and its `check-ready` passes a spec whose design waits for the owner. The skill
  uses a `keel` on PATH only when its version is the skill's own.

## [0.29.0] - 2026-12-27

### Added

- **The decision that keel keeps a program's work register** (ADR-0021). keel defines one format
  for the state of a program's work, kept in a folder the consumer chooses, and three commands for
  it, which this entry does not ship. The record narrows ADR-0003 on three clauses: what keel is,
  the cross-series memory role, and never filing into a consumer. The doctrine and
  `docs/concepts.md` now say that the memory role keeps lessons and the work register keeps the
  state of the work, and `docs/glossary.md` gains work register, entry, status page and legend.
- **The work register's format, `work-register/v1`, and its reader.** `docs/work-register.md`
  describes a folder of small JSON entries that record the state of a program: its series, the
  questions asked of the owner and the answers. `src/keel/work_register.py` folds them into one
  state and lists what it cannot place, each with its repair.
- **Where a work register is, and its rules.** `keel.work_register_store` finds a register's root
  from `KEEL_WORK_REGISTER`, the per-machine file `keel/work-register.toml` or a default under the
  user's data folder, and reads the register's optional `register.toml`. A relative root, an
  unknown key, a wrong schema or a value of the wrong type is refused with its source named.
  `docs/work-register.md` holds the table of rules with their defaults and says how to operate a
  register.
- **`keel record PROGRAM KIND --from FILE [--by TEXT]` writes one entry of a work register**
  (consumer-affecting). It gives the entry its id and its code, adds the text of a chosen option,
  and refuses with exit 1 an entry that breaks the format or a rule, or with which the program
  would have a new problem. Several processes may write to one program at once: no code is given
  twice and no reader sees half an entry.
- **`keel status`: the status page of a program** (consumer-affecting). The new command builds one
  Markdown page from a program's entries in the work register: what the program is, what runs now,
  which decisions wait for the owner and in what order, what the owner decided, what changed in the
  last days, how each code and term stands, and each problem with its repair. It writes the page as
  `STATUS.md` and prints it; `--all` prints everything and writes nothing, and with no program it
  lists what waits in each. Each part starts with a marker, `<!-- keel:section NAME -->`, by which a
  tool that copies the page finds it in any language. Every other fixed string of the page is a
  label the register's rules file can set, and a label with a line break or an unknown placeholder
  is refused. Exit codes: 0, and 2 when it cannot run. `keel record` renders the page after each
  entry, prints a decision as the page has it, and ends with the reference line, which names the
  page.
- **`keel legend`: what a code of a work register stands for** (consumer-affecting). With codes it
  prints each in full, whatever its state, with the ids of its entries; with `--for FILE` it reads
  a text and prints one line for each code the text cites. Exit codes: 0; 1 when the register does
  not hold a code or its entry cannot be read; 2 when it cannot run. `keel record`, `keel status`
  and `keel legend` now say in one line on standard error that a register has problems, with the
  command that lists them; no exit code changes for it.
- **An entry of the work register says by id which entries it means** (consumer-affecting). An entry
  goes on naming others by their codes, and `keel record` adds the common field `refers_to`, with the
  id of the entry meant by each code. A file copied in from another register no longer moves an
  answer or undoes a correction, and the page and the legend follow the id. A code that two entries
  hold is now refused with exit 1 in each field, with both ids named; `decision`, `series` and
  `blocks` take an id, as `replaces` does.
- **A name that two series or decisions of a work register hold is a problem** (consumer-affecting).
  Two sessions that record one name at the same moment both succeed, and nothing listed it. The page
  now lists the name with the codes that hold it, says which one to take back when they record the
  same thing, and which of them the owner had returned. It refuses no entry by itself. The name of a
  dropped series is free again, as that of a withdrawn decision was.
- **A second skill in the plugin, `work-register`.** It tells a session who records what in the
  work register and when, and asks for nothing where the machine has no register.
  `apply-method` points at it, and `docs/work-register.md` now says that a technical choice whose
  recommended option already applies takes no `decision`.

### Fixed

- **The work register, after a first independent reading** (consumer-affecting). `keel record` now
  refuses with exit 1 a new text for a withdrawn question and a `happened_on` more than one day
  after the clock's day in UTC. A correction of an answer keeps the text the owner chose when the
  question was rewritten since, and a correction that only changes the words of a listed problem is
  no longer refused. When the program is not open, `keel record` says on standard error that it has
  problems; and it renders the page before it prints. On the page, the line of an answer or a state
  that was voided later says so, a question that blocks only closed series does not count as
  blocking work, and the repair of an entry that names something the state lacks no longer says to
  void a question. `keel status` with no program counts the problems of each program and never calls
  one that has any idle. A label in `register.toml` that leaves out a placeholder of its default is
  refused, and the commands then exit 2; a label for a count of one may leave out `{count}`. A
  question keeps its latest text and its answer when the file of a series it blocks is damaged, and
  the problem is listed by the file that gave that text. A series that only answered or withdrawn
  questions block can be voided. The repair of a damaged file starts with a backup, and one that
  records a fact again says with which fields, also for a correction that moved an answer.

## [0.28.0] - 2026-12-26

### Changed

- **SW86c: `keel save-premortem --as <bare file name>` writes beside the spec**
  (consumer-affecting). It used to write into the current folder. A value with a folder part,
  `./name` included, still resolves from the current folder, and every message that names the
  target now prints its absolute path.
- **SW92a: the Definition of Done asks for an attack on a trust boundary.** The Review gate gains
  one box for a change that reads or writes credentials, decides a permission or moves data across
  a trust boundary. It merges into that gate, after the APPROVE line, and removes no text; what it
  displaces is reading an APPROVE and a green held-out test as proof for such a change. The list
  goes from 17 to 18 checkable items.
- **SW73a: at series close every blocking check runs once on the commit that merges.** The
  Per-section gate of the Definition of Done gains one box for the series' last PR, and the
  Implement step of `skills/apply-method` names it. The box merges into that gate and removes no
  text there; the sentence of `docs/cli-reference.md` it displaces said a hash mismatch is
  re-recorded by re-running `keel spec-hash`, and now says a new pass on the current spec clears
  it. The list goes from 18 to 19 checkable items. The note `keel re-anchor --body` prints now ends
  the same way, where it said to re-stamp.
- **SW69b: the spec template ships the amendment's form.** A `### Amendments` subsection at the
  end of the certification section states what the gate parses and carries a fenced block, copied
  out when the first amendment is written. A3 reports the block's last placeholder, the amendment's
  own text, when it is left as shipped. `keel spec-hash`'s row in `docs/cli-reference.md` names the
  form, and `CONTRIBUTING.md` admits the heading `## Amendments` too. It displaces the Anchor waivers
  note's pointer to a `## Amendment` section with no stated form, which now points at this one. The
  core template is unchanged.
- **SW58a: a premise another section depends on is measured, cited or marked unmeasured.** The
  spec template's Context says so, and that a criterion quoting another program's output cites a
  record of it in the same configuration or states the fact instead. It merges into the Context
  prompt, after its first sentence, and removes no text; it is outside the contract-note budget,
  and the core template is unchanged.
- **SW53b: the fold-ledger note says which cells are held current.** A12 checks the `artifact:line`
  cell on every run, and only a backticked snippet pins its content; the Confirmed and Sibling sweep
  cells are fold-time records. The note in the spec template and in its core copy is rewritten: it
  displaces the former note, which did not say which cells stay current, and keeps its length of 72
  words.
- **SW85a: `keel decompose-check` refuses a series review filed under the certification's own
  artifact, or written only in a fence** (consumer-affecting). D1 fails when `Series artifact:` and
  `Certification artifact:` name the same existing file, however each path is spelled and whatever
  the two reviewer names. The header declarations, D1, D2, D3 and the certifier's name are read with
  fenced text masked, as `check-ready` reads them: a `### Series review` that exists only in a fence
  is a sample, and D1 reports that no review is recorded; a `Kind: single-change` or
  `Decompose: skipped` in a fence declares nothing. A record that passed may now fail: take the
  block out of the fence, or close the fence left open above it; for one file under two records,
  run the SERIES pass as a separate dispatch over the generated series, save it to its own file and
  name that file. A path the system cannot read leaves the file rule silent. Four limits. Only one
  path of each field is read, as B2 reads it (the first backticked token, else the first word), so a
  series artifact that is an earlier round of the certification, named elsewhere in the field,
  passes; so does a copy of the certifying pass under another name, and the file that the
  `### Amendment review` names. And a certification that names no `Certification artifact:` cannot
  be compared, so the certifying pass named as the series artifact passes.
- **SW85b: the series review is a dispatch of its own.** The doctrine's two-pass note and the
  spec template's Series review block say that one pass that does both the DESIGN and the SERIES
  pass counts as the DESIGN pass only; the Decompose step of `skills/apply-method`,
  `docs/getting-started.md` and `docs/plugin-reference.md` say the SERIES pass is a separate
  dispatch. What it displaces: the reading in which one dispatch counts for both passes.
- **SW70b: a saved amendment review clears W5 and W7.** A `Spec-hash` mismatch raises neither when
  the amendment review of the certification reads `Amendment verdict:` CERTIFIED with
  `Amendment reviewer:` filled, and the file its `Amendment artifact:` names ends on a CERTIFIED
  `PREMORTEM-VERDICT:` line and records the current `Spec-hash`. The review read is the last
  subsection that titles an amendment review or writes an `Amendment verdict:` line, and it clears
  only as `### Amendment review`, outside a fence. Each of its three fields is written once; a label
  that goes on past the name, spaces and asterisks aside, with punctuation other than a possessive
  `'s`, a digit, or a word that begins with `round`, such as `Amendment verdict — round 2:`, counts
  as a line of its field and is never read; any other word before or after the name is not seen.
  Its file is not the series review's: one path of each `Series artifact:` line of the section is
  read, so a SERIES pass that no such line names first is not recognised. A verdict that
  is not written as a field line (`-`, `*` or no mark) is not seen, as in B1. A file the system
  cannot read leaves the warning, and an operator-accepted CONDITIONAL-CERTIFY keeps its W5. The W5
  and W7 messages end by naming both records, except on that close, and the W5 line of the
  Definition-of-Ready sheet and of its core copy names both. It displaces the rule that only a
  certification artifact cleared them and that a filled `### Amendment review` did not. No exit code
  changes.
- **SW96a: new pre-mortem directive text enters by displacement.** `CONTRIBUTING.md` ("Body
  budgets") says new text enters the directive body only by displacing at least as many words of
  that body in the same change; review holds this, the suite enforces only the cap. It displaces the
  sentence that held net-new directive prose for the ablation of backlog KEEL-B09, which is now
  closed: the ablation ran twice and settled nothing. KEEL-B06 and KEEL-B13 state the new rule.
- **SW72a: the SERIES-pass checklist asks that a held-out check accept every build the spec
  allows.** A clause on a literal accepts each form derived from the declared source, and one
  fixture's expected counts agree. In the same line of the directive block it displaces the clause that
  restated what a DESIGN pass cannot see, "not merely that a base exists", "when PR prompts are
  multi-authored", "across the series" and one of the two quoted examples (a "resumable" with no
  implementing PR); the block is one word shorter. `docs/doctrine.md`'s list of the checklist's
  topics gains held-out checks. The doctrine note, the Decompose step of `skills/apply-method`,
  `docs/getting-started.md` and `docs/plugin-reference.md` now say the SERIES pass is given the PR
  prompts, their DAG and their checks.

### Fixed

- **SW86b: a refused `keel init` no longer points `AGENTS.md` at a bindings file that is not
  there.** The line is appended only when `method-bindings.md` is in the target; otherwise init says
  that no pointer was written. Exit codes are unchanged.
- **SW86a: B1's and D1's messages no longer read as an authorship check.** B1's two messages state
  the rule (a reviewer other than the author) and that the gate cannot check authorship, the second
  one saying the `Reviewer:` field is missing or empty, and the grammar D1 quotes writes `<name>`
  for the series reviewer. D1's message for an absent series review, the `decompose-check` help and
  the README say that a review is or is not recorded, not that the series was or was not read.
  Verdicts and check ids are unchanged.
- **`keel check-ready` no longer exits with a traceback on an edited certified spec that ends in a
  blank line or in the closing line of a fence.** The walk that reads `Edits sections:` expected as
  many lines after fence masking as before it. `keel spec-hash` prints the same value as before.
- **A fence on a list marker's line is masked, and a line of inline code opens none**
  (consumer-affecting). A fence may open on a list marker's line (`` - ``` ``, `` 1. ``` ``, nested
  or repeated, after one to four spaces, or up to two spaces and one tab) and closes on its closing
  line or where the list item ends. A line that opens with backticks and holds another backtick
  after them is inline code: a block whose opening line is such a line is not opened there, so its
  closing line opens one. Results change both ways: a record hidden below either shape is now read,
  and a sample in a list fence is no longer read as a record. `keel spec-hash` finds the
  certification and amendment sections with the same reading, so for a spec with either shape the
  recorded `Spec-hash` may no longer match; a new pass or a new amendment review clears that. For
  any other spec the hash is the same value. The mask still does not follow every fence (KEEL-B62
  lists forms known): a sample may still be read, and text below one hidden, a second verdict that
  takes the first back included, and `keel check-ready` can then pass. Four more readers skip fenced
  text: a sample `Edits sections:` declares nothing; a sample verdict read before the real one no
  longer lets `keel re-anchor --body` rewrite a certified spec, as long as no fence the mask
  misreads hides or exposes either (KEEL-B64), and such a sample reading CERTIFIED still makes it
  refuse; without `--body`, it repairs a line only when the file's own text and the masked text both
  put it in the fold ledger and it is visible in the masked text; and the gate ledger takes kind,
  verdict, operator and whether a certification is present from what the gate read.

## [0.27.1] - 2026-12-22

A dependency patch: the December Dependabot round in one change. No gate, check, template or
command changes; the four gates and the suite pass unchanged.

### Changed

- **typer 0.27.3 to 0.29.4, with the floor raised to `>=0.29.4`.** typer 0.29 depends on pydantic,
  so keel's runtime closure gains pydantic, pydantic-core, annotated-types, typing-extensions and
  typing-inspection. The CLI's commands, options and exit codes are unchanged.
- **filelock 4.2.4 to 4.3.0** in the lock.
- **The build backend requirement is `uv_build>=0.13.10,<0.14`** (was `>=0.13.6`).
- **Development tools: ruff 0.17.3 to 0.17.6 (floor `>=0.17.6`) and ty 0.0.94 to 1.4.0.**
  `ty check src` passes under ty 1.4.0 with no code change.

## [0.27.0] - 2026-12-19

### Added

- **The method-bindings template gains a harness-free resolution form.** "Invoking the kit" listed
  three forms, one of which globs Claude Code's plugin cache and so works only where the plugin is
  installed. The template now adds the tag-pinned git install
  (`uvx --from "git+https://github.com/grimaldost/keel@v<version>" keel <command>`, or a `keel`
  installed from that tag), which needs no plugin and no `~/.claude` folder, and says the cache form
  works only where the Claude Code plugin is installed. A line under the in-session form states
  when `${CLAUDE_PLUGIN_ROOT}` is set under toolframe's adapter and sends a command written
  elsewhere to the tag form. The three existing forms are unchanged and in their order;
  `docs/installation.md` gains a section on use outside Claude Code, and
  `tests/test_templates_valid.py` pins the tag form's stem so it cannot be dropped silently.

- **keel's surfaces on other harnesses, written down and pinned** (ADR-0020). Harnesses other than
  Claude Code get keel's skill, command and agent from the Claude Code plugin folder through
  toolframe's adapter; keel ships no per-harness manifest or translated agent, and its surfaces do
  not change. The new `docs/harness-portability.md` gives, for opencode 2.2.5, a row per field of
  the agent, the command and the skill, and one for `CLAUDE_PLUGIN_ROOT`, each saying what the
  adapter does with it and whether that is kept, changed or lost, with its source: toolframe's
  adapter contract where it decides, a content probe of opencode 2.2.5 otherwise. The adapter
  expands the plugin variable in bodies and folds `argument-hint` into the command's description;
  the losses are the tier `model: opus` pins (unless the adapter's options map the alias), the
  agent's effort, its strict tool list (opencode keeps its `skill` tool offered) and the
  `opencode run "/keel-check-ready ..."` route. `tests/test_surface_portability.py` reads the page's
  four tables of front-matter keys, agent tools and plugin variables, and fails when a surface uses
  a name its table lacks or a command uses a `$` token other than `$ARGUMENTS`, so a surface edit
  that opencode may drop cannot land without its row. `docs/plugin-reference.md` points to the
  page.

## [0.26.0] - 2026-12-07

### Added

- **D3: the series' checks run once on the base, and the run is recorded** (SW66a, the 2026-11-28
  keel triage; `(consumer-affecting)`: a series spec that passed `keel decompose-check` on 0.25.1
  fails D3 until the run is recorded). A series' blocking checks were certified by reading and
  first run by an implementer: workspaces met a red base, checks that could not run on their
  shell, and acceptance clauses that could not fail. The `### Series review` block gains
  `- **Base gate run:** <path>`, a repo-relative file saved beside the spec, and
  `keel decompose-check` adds D3, which fails when a recorded review names no such file or names
  one that does not exist. D3 checks only that the file exists (ADR-0003); like D2 it reads only a
  recorded review, so a spec with no review still fires exactly D1, and a `single-change` spec or
  `Decompose: skipped` stays n/a. The spec template's field carries its guidance as plain prose,
  the apply-method Decompose step names the mechanism and the record's content rule, the
  walkthroughs in `docs/getting-started.md` and `docs/plugin-reference.md` name the record, and
  the `D1/D2` mentions in the CLI reference, glossary, doctrine and CONTRIBUTING now read D1-D3.
  `docs/evidence.md` pre-registers D3's triggers against a manual tally, since decompose-check is
  not ledgered. The decompose-check corpus gains D3's positive control.
- **`keel save-premortem <spec> <source> --as <path>` saves a pre-mortem pass verbatim** (SW52a,
  the 2026-11-28 keel triage). Every pre-mortem round ended in a hand transcription or a one-off
  script, because the reviewer agent is read-only and asked the caller to stamp `keel spec-hash`
  into the file by hand. The command writes `Spec-hash: <hash>`, one blank line, then the pass
  with CRLF turned to LF and nothing else changed. `<source>` is a subagent transcript (the
  `message` of its last `SubagentHandback` input), a file, or `-` for stdin; it is read as bytes
  and decoded as UTF-8, so `§ — →` survive on Windows, and a source that is not UTF-8 exits 2. It
  refuses (exit 1, nothing written) an existing file, a pass whose first line does not name the
  file, and a transcript with no hand-back. The agent wrapper's second line now names the command
  instead of the hand stamp, and its first line also admits the save path the dispatch names, so
  a SERIES pass saved as `<spec-stem>.series-premortem.md` is accepted; to stay within the
  wrapper's 550-word cap this displaces the clause "so the two can never drift" after "and
  nothing else" (the reason stays in `tests/test_premortem_agent.py`). The Definition of Ready's
  Part B save item (full and core sheets) and both spec templates' certification note name the
  command in place of "a `Spec-hash:` from `keel spec-hash`", at the same word count. The
  apply-method skill's pre-mortem and SERIES saves, `docs/getting-started.md` and
  `docs/plugin-reference.md` name the command, and the CLI reference gains its row. `keel
  spec-hash` stays: it defines the hash the new command writes.
- **W12: a `../` sibling cited from a linked worktree resolves beside the main worktree** (SW51a,
  the 2026-11-28 keel triage). Every path resolved against the spec's git root, so in a linked
  worktree under the main checkout (`.claude/worktrees/NAME`) a `../railform/...` citation landed
  inside the main checkout and failed A5, A6 or A11 while the sibling sat on disk beside it; the
  workaround, a replica with junctions to each sibling, was written three times. Now a `../` path
  that does not resolve from a linked worktree's toplevel is tried again from the main worktree,
  and when it resolves there W12 warns, naming the path, the toplevel that missed and the main
  worktree's own path; line range and snippet are still verified against the file found. The
  linked worktree is recognised from files with no git call: the `.git` file's `gitdir:` names a
  directory holding a `commondir`, and the main worktree is the parent of the common directory it
  names, each value resolved against the directory of the file that holds it, so relative paths
  work. A submodule (its gitdir has no `commondir`) or an unreadable gitdir resolves as before. The
  retry reaches A5's concept rows and the anchor resolution A6, A11 and A12 share; A9, B2, D2, A13
  and W11 keep the toplevel, and a sibling missing beside the main worktree too still fails, with
  the A5, A6 and A11 messages unchanged. Exit codes are unchanged, so no spec can newly fail. The
  check budget is paid by pre-registration: `docs/evidence.md` gains two rows naming W12. The
  reference block gains a W12 line, identical in the full and core sheets; the DoR prose is
  untouched. W12's positive control builds a real repository with a linked worktree in
  `tests/test_check_ready.py`, so the adversarial corpus's coverage exception becomes A3, W10 and
  W12. The CLI reference's `../` paragraph, the glossary's check range and the catalogue comment in
  `src/keel/models.py` gain W12.
- **W13 and a `## Close-out acts` table: owner acts leave the agent steps** (SW57a, the
  2026-11-28 keel triage). Series certified acts their executing session could not run: a
  release whose acceptance needed two of the owner's checkouts moved surfaced only at release
  time, and a DoR caught one only because a reviewer read for it; no template field said who runs
  an act. The spec template gains a `## Close-out acts` section after the manifest, with the table
  `| Act | Execution | Step | Precondition |`: Execution is `agent` or `owner`, Step is a manifest
  PR or `operator` (the final operator step, whose row names in prose the commit it ran at), and
  Precondition names what must hold first, saying what only the owner can satisfy, or `none`. A
  section of its own, not a manifest column, because release acts belong to no numbered section
  and A4's bijection would refuse a row for them. W13 warns once per row whose Execution is `owner` and whose Step names a PR of the
  manifest, quoting the act and the PR. W13 is a Part A warning, so it runs under
  `--structure-only` too. A series spec without the table gets no W13 and counts no candidate, so
  its silence is not a clearance of the spec's owner acts. Exit codes are unchanged, so no spec
  can newly fail. The check budget is paid by pre-registration: `docs/evidence.md` gains two rows
  naming W13, counted on specs that carry the table. The reference block gains a W13 line,
  identical in the full and core sheets; the DoR prose is untouched, and the template's guidance
  is plain prose outside the italic-notes cap, so no capped body grows and nothing is displaced.
  The core spec template and the pre-mortem directive are unchanged: the row's environment lens
  is net-new directive prose and waits for KEEL-B09. The adversarial corpus gains W13's positive
  control and a negative one (the owner act on the `operator` step); the glossary's check range
  and the catalogue comment in `src/keel/models.py` gain W13.
- **`keel check-anchors <spec>...`: a read-only anchor check a project can bind in CI** (SW67a,
  the 2026-11-28 keel triage). Certified specs' anchors rot after merges nobody gates, eight stale
  citations from other series' merges and nine at one series' close, and the anchor checks ran only
  inside `check-ready`, which a CI job cannot bind: it records a ledger line and wants a
  certification. The command prints each A6, A11, A12, W3, W6 and W12 finding of
  `keel check-ready --structure-only` on a spec, an error as `<spec>: <check> <coordinate>:
  <message>` and a warning as `<spec>: <check>: <message>`, and `<spec>: no anchor findings` for a
  clean one. The findings are taken from that gate's own run, so the masking of fenced examples,
  the fold ledger and waived anchors, and the `../` resolution of W12, are the same by
  construction, and in-repo tests assert the equality, a stale fenced example, the warnings, A11
  and W12 included. R1 and the other findings that are not an anchor's are not reported. It exits 0
  when every spec was read, findings or not, so drift reports without failing a merge, and 2 when
  a spec cannot be read, after reading the rest. It runs no B1, so an uncertified spec reads like
  a certified one, and writes no gate-ledger line. The bindings template's gate row suggests it in
  CI on the project's spec files named one by one, not a glob over the design folder, which would
  also read the pre-mortem passes and base-gate records saved beside a spec, whose anchors are
  history; it sits beside `keel check-ready` on changed specs for a project that wants to block,
  and the CLI reference gains its row.

## [0.25.1] - 2026-12-06

A patch of six corrections from the 2026-11-28 triage: A6 reads a snippet wrapped to the next line,
D1 compares the series reviewer with the certifier, `keel init` copies nothing when it refuses, the
upgrade hint gives the pinned-install form, and W5, W7 and CONTRIBUTING say what the gates read.
A6 and D1 can now fail specs that passed; no check id is added or retired, and the catalogue still
holds 27 ids.

### Fixed

- **A6 reads a snippet that wraps to the next line** (`(consumer-affecting)`: a spec whose wrapped
  snippet does not match its line now fails A6). The sheet says A6 checks "the backticked token
  right after the anchor", and a snippet that opened the line after an anchor ending its own was
  never compared, so a wrong citation passed. It is now read; anything else after the anchor on its
  line, a full stop included, or a blank line between, ends the chance, so a code term opening a
  sentence that the anchor's line ended is not a snippet; nor is the line under a heading anchor,
  nor a range anchor (`path:a-b`), which is now never read as a snippet on either line. The pattern
  is the one A6's candidate count and `re-anchor` share; `re-anchor` reads line by line and is
  unchanged, so `re-anchor --body` does not repair a drifted wrapped snippet that A6 now reports:
  put the snippet on the anchor's line, or fix it by hand. The A6 line of the sheet is unchanged.
- **D1 compares the series reviewer with the certifier** (`(consumer-affecting)`: a series review
  that names the reviewer who certified the spec now fails D1). The message promised "not the
  reviewer who certified the spec" and no input could fail it while the field was filled. The
  `Series reviewer:` value is compared with the certification's `Reviewer:`, ignoring case,
  spacing, backticks and asterisks; the empty-field message now says the gate compares the two
  names and cannot check authorship, and `docs/cli-reference.md`'s row says what D1 compares. The
  decompose-check corpus gains the matching positive control.
- **`keel init` checks every destination before copying any file.** A collision in the middle of
  the kit used to stop the run after the earlier templates were copied, leaving them in the
  target; now a refusal copies nothing, and its message names the first collision and how many
  more there are. The `AGENTS.md` pointer step still runs on a refusal, as before.
- **The upgrade hint fits the documented install** (`(consumer-affecting)`: the version WARN
  line's text changes). `uv tool upgrade keel` keeps a git install at the tag it was pinned to,
  and `docs/installation.md` gives that pin (`@v<version>`) as the way to hold gate semantics
  still; the WARN line, `/keel-check-ready` and the
  `check-ready` row of `docs/cli-reference.md` now also give
  `uv tool install --force "git+https://github.com/grimaldost/keel@v<newest>"`, the WARN line with
  the newest version filled in.

### Changed

- **W5 and W7 say what clears them.** W7's message ended "The reviewer has not seen it (B2)",
  which read as if recording a reading of the amendment would clear it, and the author of keel's
  own 0.25.0 spec wrote that into the spec. W7's message and the sheet's W5 and W7 lines now say
  that only a certification artifact recording the current `Spec-hash` clears them, that a filled
  `### Amendment review` does not, and (the W5 line) that after a recertifying pass a later
  amendment edit reads as W5. No check's behaviour changes. In both the full and the core sheet,
  W5 grows from 28 to 49 words and W7 goes from 53 to 59 (the cap is 61 per entry); the room is
  paid for by compressing W5's operator-close clause ("suffixed with the operator-close pointer
  when the recorded verdict is" becomes "with the operator-close pointer on") and W7's wording
  ("the hash the artifact recorded" becomes "the recorded hash", "which the reviewer has not
  seen" becomes "unseen by the reviewer", and "expected honest state" becomes "expected state").
- **CONTRIBUTING names the amendment form the gate reads.** "Release discipline" said a
  post-certification change lands as "a new or amended `### §N`", a form the gate never reads as
  an amendment; it now says: inside a section headed exactly `## Amendment`, an item naming the
  `§N` it amends, with its own acceptance criterion.

## [0.25.0] - 2026-11-21

A minor release: keel ships its own work-unit nouns as a resolvable vocabulary, `keel vocabulary`
prints it and writes it as a marked block into a repository's instruction files, and the
pre-mortem reviewer reads unit nouns against a vocabulary its dispatcher pastes. No
Definition-of-Ready check changes, and the catalogue still holds 27 ids. `keel check-ready` gains
one warning line for a stale or missing vocabulary block, with no check id, which never changes the
exit code. The pre-mortem directive block did not grow.

### Added

- **A work-unit vocabulary resolver.** `keel.vocabulary` resolves the nouns a directory's work is
  named with, in three layers: keel's own nouns (each sense resting on a glossary phrase, with
  `pass` allowed), a user-level `vocabulary.toml` (`KEEL_VOCABULARY`, else the XDG config folder)
  whose additions apply only to a directory in scope, and a project `.keel/vocabulary.toml` at the
  git top level that replaces both or declares the project not bound. A directory is in scope when
  an instruction file on its walk carries keel's vocabulary block, and the digest is a sha256 over
  exactly what that block renders, the noun names and the rule, so it is the same on every machine.
- **`keel vocabulary [PATH] [--json]` (consumer-affecting).** The command prints what the resolver
  returns for a directory (the current one by default): the resolved path, each layer with its
  source, the scope, each noun with its layer, axis and senses (each with its glossary phrase), the
  allowed terms, the rule, the retired nouns, the notes and the digest, or `not bound — <reason>`.
  `--json` prints the same as one object with the keys `path`, `in_scope`, `layers`, `nouns`,
  `allowed`, `rule`, `retired`, `notes`, `not_bound` and `digest`. Exit codes: 0 resolved, a
  not-bound project included; 2 a malformed vocabulary file, an unreadable instruction file, or a
  PATH that is not a directory, printing the error that names the file or the path.
- **`keel vocabulary --write`, `--check` and `--file` (consumer-affecting).** `--write` resolves
  the vocabulary with scope assumed and writes it as a block between two marker lines, the begin
  line carrying the digest's first 12 hex digits, rendering the noun names, the rule and a line
  naming `keel vocabulary`. It writes the root's `AGENTS.md`, creating it when absent and saying
  so (unlike `keel init`, which never creates one), and the root's `CLAUDE.md` when one exists; the
  root is PATH's git top level, else PATH itself. An existing block is replaced in place, every
  byte outside it and the file's newline style kept. It exits 2, changing nothing, on a file whose
  first lines, the block's own left out, declare it generated, on a file with a malformed block
  (two begin markers, a begin marker without an end, or a digest that is not 12 lowercase hex
  digits), on a file it cannot write or read as UTF-8, on a `--file` whose folder does not exist,
  and on a not-bound project; a write that still fails puts back the files already written.
  `--check` exits 0 when every file carries a block with the resolved digest, 1 when a block is
  missing or stale (printing both digests) or malformed (printing the repair), and 2 on a
  malformed vocabulary file, an unreadable instruction file or a `--file` whose folder does not
  exist; it judges against the vocabulary as resolved on this machine. `--file FILE`,
  repeatable, names the files instead. Both exit 2 on a PATH that is not a directory, and
  `--write` with `--check`, `--json` with either, or `--file` without either is a usage error
  (exit 2).
- **`keel check-ready` warns on a stale vocabulary block (consumer-affecting).** Before the verdict,
  the gate finds the nearest folder on the spec's walk whose `AGENTS.md` or `CLAUDE.md` carries
  keel's vocabulary block, resolves the vocabulary there, and judges every instruction file in that
  folder: one with a block whose digest differs prints `WARN: the vocabulary block in <file> is
  stale (block <a>, resolved <b>) — run keel vocabulary --write`, and one without a block prints the
  same line with `is missing (resolved <b>)`. It stays silent with no block, on a not-bound project,
  and when no project file applies and no user-level file is present (`KEEL_VOCABULARY=off`
  included), the last two decided before any instruction file is read; a project's own noun list
  is judged on any machine. A fault on this path (a malformed vocabulary file, an unreadable or
  undecodable instruction file) prints one line naming it and never raises. Like the upgrade
  notice, the line has no check letter, is not written to the gate ledger, and never changes the
  exit code.

### Changed

- **railform re-pinned to 0.4.0.** CI, the tag watch and the pre-commit entry now pin the
  railform 0.4.0 release, and `adopt` regenerates the hook wrappers (which gain railform's egress
  extension point) and rewrites the `gate` job's `runs-on` line. keel's `railform.toml` needed no
  change: it sets neither `private_refs.names_file_env` nor `private_refs.names_enabled`, which
  0.4.0 removes. From this pin `railform private-refs`, in the hook and in CI, judges
  home-directory paths only: no project gate checks names, and that check takes an environment's
  egress hook, which railform does not ship.
- **The pre-mortem reviewer reads unit nouns.** The directive block's profile paragraph now loads
  two lenses before the spec is read: the sheet the header's `Profile:` selects, as before, and,
  when the dispatch pastes one, the output of `keel vocabulary`. Against it, a unit noun outside the
  list, or a listed noun in a sense the list does not record, is an advisory finding of severity
  MINOR at most, never a condition and never by itself a reason for a verdict other than CERTIFIED;
  an allowed term is never a finding, and with no vocabulary pasted the reviewer infers none and
  raises no noun findings. A displacing rewrite (CONTRIBUTING, Body budgets): the lens is paid for
  by wording compressed elsewhere in the directive block, with no directive dropped. The compressed
  clauses are the source-grounding and generated-artifact checks; the stale-referent check's SHA
  clause; the word "recorded" repeated in the stress-test check; the staged-files check, where "the
  orchestrator's file-staging step" became "the orchestrator"; the freshness-gate clause, which
  loses its two leading "And"s and the restatement "it is not deferrable" and reads "EVERY source
  change" for "EVERY change to its source"; the disconfirming-test sentence, which leaves "the one
  observation that would confirm or refute it" to the `disconfirming_test:` field that already says
  so; the `cleared:` and `conditions:` framing; the `Unverified-offline: <N>` sentence; the
  convergence rule's "rather than forcing", now "not"; the rising bar's opening "on a re-review the
  bar for BLOCKER/MAJOR rises"; and the SERIES-pass checklist's opening condition, its word
  "actually" and its per-PR item's "not just its own PR". The block's word count did not grow: 1668
  words before, 1659 after. The `apply-method` skill's two dispatch steps, the Specify step's pass
  and the SERIES pass, paste the output of `keel vocabulary` for the spec's folder beside what they
  send, unless that output reports `not bound` or an error, in which case they paste nothing and the
  reviewer raises no noun findings; the glossary gains a `vocabulary` entry (the three layers, the
  block and the digest), and `concepts.md` names `keel vocabulary` as where a project's own list is
  resolved.
- **"When / who" in the pre-mortem template tells the dispatcher to paste the vocabulary.** The
  "Who" bullet still names who runs the pass (a fresh agent that did not author the spec, the
  bundled `pre-mortem-review` agent, an orchestrator's pre-series hook, or a manual pass) and now
  adds that whoever dispatches it runs `keel vocabulary` in the spec's folder and pastes its output,
  unless the output reports `not bound` or an error, in which case nothing is pasted; the lens
  reads nouns only against a pasted vocabulary. A displacing rewrite (CONTRIBUTING, Body budgets)
  inside the "Who" bullet: the cut words are the parenthetical "a stateless pass, so the judgment is
  externalized, not the author's own", and the "can execute it, or run it as" scaffolding around
  the three ways to run the pass. The section's word count did not grow: 148 words before, 148
  after; the fenced block is untouched. A new test, `tests/test_premortem_vocabulary_lens.py`, pins
  the lens clauses of the block, the two dispatch steps of the `apply-method` skill, and this
  section's mention of `keel vocabulary` and `not bound`, one case each.
- **The glossary names keel's units of work.** `docs/glossary.md` gains entries for *program /
  series / task; wave* (the three nested scopes, and the two senses of *wave*), *phase* (one of the
  eight lifecycle phases, and the larger stretch of work some keel text means) and *round* (one
  repetition of a review pass, and a work round that runs a named subset of the phases);
  `docs/concepts.md` and `docs/phases-reference.md` point at them, and `concepts.md` says a
  project's own names for its work units are project knowledge it keeps (ADR-0003).

## [0.24.2] - 2026-10-27

A patch: the triage template names its ground, the pre-mortem file name is stated once, and A12's text says
which anchor it holds. No check's behaviour changes, and the catalogue still holds 27 ids.

### Changed

- **The triage template names its ground.** `reflection-triage.md` step 3 checks existence with
  `git ls-files` or `git grep` on the fetched remote ref, never the working tree; a row whose target
  an open pull request changes is written "in flight (PR #n)", and the doc header lists the open pull
  requests consulted beside the commit.
- **The pre-mortem file name is one rule.** `<spec-stem>.premortem.md` is round 1 and round N is
  `<spec-stem>.premortem-r<N>.md`, stated in the `pre-mortem-review` agent and echoed by both spec
  templates, whose `Certification artifact:` field now leads with the latest round's file (B2 reads
  the leading path token). The Definition-of-Ready artifact items, the directive's output handling,
  `apply-method`, the getting-started guide, the glossary, the method bindings and ADR-0014 follow.
  No check's behaviour changes.
- **A12's text says which anchor it holds.** The line reads "in its first anchor cell" instead of
  "in any cell", in both the full and the core Definition of Ready (59 to 61 words, the line cap). The
  check's code is unchanged.

## [0.24.1] - 2026-10-27

A patch: the retired Definition-of-Ready check ids are held by one constant instead of literal sets in
the tests. No check's behaviour changes, and the catalogue still holds 27 ids.

### Fixed

- **The retired check ids are held by a constant.** `RETIRED_CHECK_IDS` (`src/keel/models.py`) holds
  A10 and A14, and the check-budget and `check-ready` tests read it instead of a literal set; the
  warning ids the reader test expects come from `DOR_CHECK_IDS`. `docs/evidence.md`'s
  pre-registration paragraph no longer lists A10 as uninformative by construction. No check's
  behaviour changes.

## [0.24.0] - 2026-10-26

`keel init` now points the project's AGENTS.md at the method, and the changelog and version gates
run from railform, re-pinned to 0.3.0. No Definition-of-Ready check changes: the catalogue still
holds 27 ids, and the budgeted bodies are unchanged from 0.23.0 apart from the version stamps.

### Changed

- **`keel init` points the project's AGENTS.md at the method** (`(consumer-affecting)`: init can now
  write outside `<target>`). It finds the project root (the git top level of `<target>`, else the
  current directory when the kit is inside it) and, when the root's `AGENTS.md` lacks it, appends one
  line naming the method and the bindings file relative to that root; with no `AGENTS.md` it creates
  none and says so. The step also runs when the copy refuses, so a second run leaves the file as it was.
- **railform re-pinned to 0.3.0.** CI, the tag watch and the pre-commit entry now pin railform
  0.3.0, and `adopt` writes a marked `.gitattributes` region that pins `.githooks/**` to LF, so
  the hook wrappers keep LF on every checkout. keel's `railform.toml` needed no change: it adds no
  placeholder and sets none of the keys 0.3.0 classifies as loosening.
- **The changelog and version gates run from railform.** CI's `railform` job now judges the
  changelog (record or declare per commit, a release heading that moves the version forward, the
  advisory `(consumer-affecting)` marker) and the eight version sites, and the release check
  judges tags from v0.22.0 on. `scripts/changelog_currency.py` and `scripts/bump_version.py` are
  deleted, along with the tests that loaded them; the sites and the record rows live in
  `railform.toml`, and `railform version-sites --bump x.y.z` writes the sites at a release.
  Behaviour that differs from the deleted job: the changelog check reads each commit of a pull
  request, not the combined diff, so a commit that ships a kit path records it or carries the
  trailer `Changelog: none (<reason>)`.

## [0.23.0] - 2026-10-24

The Definition-of-Ready catalogue holds 27 ids (`DOR_CHECK_IDS`, `src/keel/models.py`): W11 is
added, admitted by a pre-registered row in `docs/evidence.md`, and A10 and A14 are retired, from 29.
Body budgets after: directive 1,668/2,050; contract notes 468/500; agent wrapper 546/550;
Definition-of-Ready prose 949/950; reference-block maximum 61/61 (W11's line is 57).

### Removed

- **Checks A10 and A14 are retired** (`(consumer-affecting)`: a spec whose only findings were A10
  or A14 now exits 0 where it exited 1, and `check-ready`'s probes, the gate ledger's rows and
  `keel gate-health` no longer carry either letter). The owner's decision of 2026-10-19, on checks
  that never fired in any use: on the gate ledger's field rows A10 had 1,097 candidates across 208
  distinct spec revisions in 19 repo names and A14 had 208 across 208 in 22, with 0 fires for
  both, against the A7 bar of 40 candidates across 15 revisions in 3 repos
  (`docs/evidence.md`, "A10 and A14 retired", records the figures, the bar and what is given up).
  A10 failed a spec whose prose claimed an invariant "enforced" against a status-table row marked
  otherwise; A14 failed a `Profile:` token that names no sheet. Both letters leave `DOR_CHECK_IDS`
  and are not reused, so **the catalogue holds 27 ids, from 29**; the `definition-of-ready.md`
  reference block (full and core) drops their two lines, the spec template drops the A10 note, and
  the check functions, their probes, tests, positive-control mutants and the
  `test_enforcement_window` module go with them. Old ledger rows that name either letter are left
  where they are and `gate-health` skips them. The Enforcement-status table and the `Profile:`
  field stay in the spec template, and `test_templates_valid` now reads the profiles from the
  template's own note and holds them to the sheets that exist, where it read A14's constant. The
  spec template's contract notes go from 499 to 468 words, under an unchanged 500 cap. Removing
  two checks displaces nothing and adds no prose.

### Added

- **`keel check-ready` reads the pre-mortem's `Unverified-offline: N` count** (W11, KEEL-B14, triage
  Q6b). The directive has asked for the count on the line before the verdict since ADR-0014, and no
  gate read it, so a claim the reviewer could not execute rode to certification looking the same as
  a traced one. When the recorded verdict is CERTIFIED and the named certification artifact carries
  a line-anchored count, W11 reads the last one and warns when it is above 0, naming it. It reads
  the count bare, bolded whole or as a bolded field label, with trailing prose; a `<N>` schema quote
  is not a count. Any other verdict, no artifact, a missing file and `--structure-only` leave it
  silent and uncounted; a count of 0 is a candidate that stays silent. It warns rather than fails
  because the count cannot tell a claim that needs a live environment from one a read-only reviewer
  could still trace, and exit codes are unchanged, so no spec in flight can newly fail. The
  Definition-of-Ready sheet's Part B gains the distinction as a checklist item, in the full and core
  sheets: only a claim needing a live environment rides open, and the reviewer traces a statically
  traceable one before certifying. It displaces the Gate result paragraph's restatement of the
  opening section's pass rule ("Ready only when Part A is well-formed and ... `keel check-ready`
  enforces both halves"), which now reads "Ready ✅ needs both halves"; DoR prose goes from 942 to 949
  of 950. The reference block gains a W11 line (57 words, cap 61), identical in both sheets. The
  check budget is paid by pre-registration: `docs/evidence.md` gains two rows naming W11, a cut on
  zero fires at the standing bar and, if W11 fires on most of its candidates, a split of the count
  in the directive rather than a promotion to failing. The adversarial corpus's staged artifact now
  records `Unverified-offline: 0`, and a new mutant sets it to 2 and fires exactly W11.

### Changed

- **The pre-mortem's population clause covers the design's domain, not only a cleanliness
  claim** (KEEL-B13, triage Q6a). The clause read "a 'green on arrival / verified clean' claim
  must enumerate the FULL matched population", so it applied only where the author claimed
  something was clean, and assumptions about the space the design operates over rode through
  certification declared but unchecked. It now asks the reviewer to enumerate the real input's
  distribution over the discriminating field, each guarded entry point's declared input types,
  and every enumerated mode, confirmed implementable by the design's mechanism. No probe is
  added. The rewrite displaces the old clause word for word, so the directive stays at
  1,668/2,050 and nothing else is displaced; KEEL-B09 gates net-new directive prose only. The
  clause's scope-read sentence, which `tests/test_premortem_agent.py` pins, is kept as it was.
- **CHANGELOG.md may carry one `## [Unreleased]` heading above the newest release.** Changes that
  merge between releases collect there, and the release cut renames it to `## [x.y.z] - date`.
  `test_changelog_heading_chain_is_intact` accepts it only as the first H2; the version sites
  read the first SemVer heading, so they are unchanged. The changelog gate's marker arm reads that
  section (else the newest release section), and CONTRIBUTING step 4 and `AGENTS.md` say to record
  there and bump at the release cut.
- **`Post-fold coherence:` is named where the deleted `/keel-premortem` duties moved.** The 0.22.0
  replacement map says `docs/getting-started.md` steps 4 to 6 cover the caller's fold and record
  steps, but step 6's list of certification fields and the `apply-method` skill's Specify step
  omitted the field the command had named, and `check-ready` does not read it. Both now name it;
  the field itself is unchanged in `spec-template.md` and `definition-of-ready.md` Part B. A
  short clause in each of two uncapped files, no new check and no agent-wrapper words (546/550).

## [0.22.0] - 2026-10-08

A narrower plugin and a gate that sheds a check on evidence. Three commands that no session ran
are gone, the bundled reviewer runs on a fixed tier, `keel gate-health` reads only field rows, A7
warns instead of failing under the rule `docs/evidence.md` pre-registered for it, and the
Definition-of-Ready catalogue can no longer grow without something paying for the new check. The
one gate change removes failures, so no spec that passed on 0.21.1 can newly fail. The catalogue
holds 28 ids (`DOR_CHECK_IDS`, `src/keel/models.py`), none added or removed. Body budgets after:
directive 1,668/2,050; contract notes 499/500; agent wrapper 546/550; Definition-of-Ready prose
942/950; reference-block maximum 61/61.

### Removed

- **`/keel-apply`, `/keel-premortem` and `/keel-triage`.** In the maintainer's sessions of the
  2026-07-26..09-26 field window keel ran 493 times in 14 of 230 sessions: 488 through the CLI, 4
  through the `apply-method` skill, 1 through `/keel-check-ready`, and none through these three. Each one's work has a home
  that stays. Ask for the method in plain words and the `apply-method` skill loads; start in plan
  mode to see the phases before anything is edited. The pre-mortem is the `pre-mortem-review`
  agent dispatched as a native subagent (`@agent-keel:pre-mortem-review <spec>`, or ask Claude to
  run it); the caller's fold, save and record steps are `docs/getting-started.md` steps 4 to 6
  with `definition-of-ready.md` Part B as the reference, and the `apply-method` skill now carries
  the save-and-record step too. The SERIES pass is the same agent dispatched at the generated
  series, saved as `<spec-stem>.series-premortem.md` and gated by `keel decompose-check`; the
  `apply-method` skill's Decompose step and `docs/getting-started.md` step 6 say so. Reflection triage is `reflection-triage.md` (`keel show
  reflection-triage`). `docs/plugin-reference.md` maps each command to its replacement. A
  project's `method-bindings.md` or design doc that names one of the three should name the skill,
  the agent or the template instead.

### Changed

- **`/keel-check-ready` is for a person to type.** Its front matter sets
  `disable-model-invocation: true`, so the model no longer runs it on its own and calls
  `keel check-ready` directly. A test holds every file under `commands/` to that.
- **The `pre-mortem-review` agent runs on a fixed tier.** Its front matter adds `model: opus`,
  `effort: high` and `omitClaudeMd: true`. Without them the agent inherited the dispatching
  session's model and effort, so the same spec got a frontier pass at maximum effort from one
  session and a cheap pass from another, and it read the user, project and local CLAUDE.md files
  (managed policy files still load). A cold
  reading of a spec against the code scores 85 on the choosing-models rubric, the strong tier.
  Claude Code's plugin components reference lists all three fields for plugin agents. A caller
  that passes a model on the dispatch still overrides `model`, `CLAUDE_CODE_EFFORT_LEVEL` still
  overrides `effort`, and `omitClaudeMd` needs Claude Code 2.1.271 or later (an older one ignores
  it).
- **A7 warns instead of failing** (`(consumer-affecting)`: a spec whose only finding is A7 now
  exits 0 where it exited 1). The first row of `docs/evidence.md`'s pre-registered table fired: on
  the gate ledger's field rows A7 had 79 candidates across 42 distinct spec revisions in 12 repo
  names, and on the three names that are certainly distinct repositories, 66 candidates across 37
  revisions. It never fired, and its positive control (the
  `A7-number-collision` mutant) fires. It still names the colliding ADR. One field fire returns it
  to failing, per the table's second row. A9 does not clear the bar (40 revisions, one
  repository) and is unchanged. The reference-block line and `adr-template.md`'s note say "warns";
  `docs/evidence.md` records the figures.
- **`keel gate-health` leaves out the rows keel's own test suite wrote, and counts them.** Before
  0.21.0's hermetic conftest every CLI test appended a row whose repo is a pytest `tmp_path`
  directory (the test's name cut to 30 characters, then a counter). A row is left out only when it
  has that shape and was written by keel 0.21.0 or older, so a real repository named like
  `testbed2` keeps every row from 0.22.0 on, and `--repo` reads the repository it names whole. On
  the maintainer's ledger 2,394 of 2,898 rows are left out, leaving 504 field rows. The table
  gains `candidates`, `revisions` and `repos` columns, the units the pre-registered dispositions
  are written in. A revision is a spec's content, counted once however many directories ran it,
  `revisions-fired-on` now counts the same way, and `fire-rate` divides it by revisions with an
  opportunity where it divided by runs; `repos` counts directory names, so two
  worktrees of one repository count twice, and the footer says so.
- **W4's message** points at `definition-of-ready.md` Part B for saving the pass's output, instead
  of the deleted command file.
- **Private tool names are gone from the published tree.** The doctrine (its mechanism map and
  one §2 note), `docs/concepts.md`, the `apply-method` skill and three kit templates (`README.md`,
  `method-bindings.md`, `pre-mortem-prompt.md`'s When/who section) used one as the example series
  orchestrator; they now name convoy, with what convoy does not cover (injections, reflection
  extraction) left to the project, or the role. Six ADRs (one of them redacts a second name) and
  the entries that cited it in the 0.1.0, 0.5.0, 0.6.0 and 0.7.0 sections carry the `…`
  redaction mark, and the three tagged sections among them are exempted by name from the
  tagged-section lock. Two lines that pointed at that tool's scorer for a default tier now say
  the orchestrator's default tier. `tests/test_doctrine_bindings_currency.py` forbade two dead
  skill names in the doctrine; it now pins the Route & Budget row's own cells instead of carrying
  the names.

### Added

- **A budget on the check catalogue.** `tests/test_check_budget.py` fails when `DOR_CHECK_IDS`
  gains an id, against the merge-base with `origin/main`, that the same change does not pay for by
  removing an id or demoting one to warn-only, and that no row of `docs/evidence.md`'s tables names
  in its first cell. The catalogue went from 25 to 28 ids between 0.20.0 and 0.21.0 with none
  removed; the test holds the rule, not that count, so removing or demoting a check never fails
  it. CONTRIBUTING states it as Gate health 3b.

## [0.21.1] - 2026-10-07

Fixes from a read-only review of 0.21.0. A13 no longer reads the template's own
`none | <path …>` header line as a register path, `keel re-anchor --by-content` says when the
ref cannot be read at all instead of blaming the file, and the docs, the backlog and the
pre-commit hooks are brought up to date. The one gate change only removes findings, so no spec
that passed on 0.21.0 can newly fail. Body budgets are unchanged: directive 1,668/2,050; contract
notes 499/500; agent wrapper 540/550; Definition-of-Ready prose 942/950; reference-block maximum
61/61.

### Changed

- **A consumer project's name is gone from the published tree.** Two `docs/backlog.md` citations,
  a report stem and a cross-repository anchor, now use the `…` redaction the backlog's own
  citation convention prescribes, and the adversarial corpus's `A6-absent-sibling` mutant cites
  `../sibling/src/tinyetl/regions.py:3`. The mutant only needs a path that leaves the repository,
  and it still fires exactly A6.
- **`docs/backlog.md` records what 0.21.0 shipped.** KEEL-B12, B15, B20, B23, B24 and B56 each
  gain a Status line naming the 0.21.0 entry that shipped them and what was left: B12 is shipped
  (Q7c completed the after-spend half), B15's kit-version comparison and B20's `ext:<alias>`
  grammar were deliberately not built, B20's other half shipped by a different route (the
  `Anchor waivers` table), and B23 shipped as a test-only change with no entry of its own.
- **Two install-path docs state the current facts.** `docs/getting-started.md` called the kit
  `keel init` copies "ten-file"; it copies twelve, and the line now gives no count and lists the
  two files it had left out (the requirements register and the pre-mortem profiles), with
  `docs/templates-reference.md` still the full list. `docs/installation.md` said tagging lags the
  shipped version; every release from 0.4.0 is tagged `v<version>` at the commit that merged it,
  so `@v<version>` is the pin.
- **The pre-commit ruff hooks run the locked ruff.** `.pre-commit-config.yaml` pinned
  `ruff-pre-commit` at v0.15.0 while `uv.lock` and CI run ruff 0.16.9, so a commit could be
  linted and formatted by a different ruff than the gate that judges it. The `ruff` and
  `ruff-format` hooks are now local hooks that run `uv run ruff check --force-exclude --fix` and
  `uv run ruff format --force-exclude`, the way the `ty` hook already ran, so the lock is the one
  pin and a dependency bump moves both.

### Fixed

- **A13 reads a leading `none` as "no register declared", whatever follows it.** The spec
  template's header line is the menu `- **Requirements:** none | <path to the register, …>`, and
  `_register_path` compared the WHOLE value with `none`, so a fresh `keel new-spec` stamp fell
  through to the path branch and failed A13 with "a requirements register at 'none'" on top of
  its expected placeholder findings. The check now reads the leading token, as it already did for
  a path, and treats `none`, `n/a`, `-` or `—` there (trailing `.`, `,`, `;` or `:` ignored) as no
  register, so `none (the owner gave no standing orders)` declares none too. The template's
  `Requirements:` line is unchanged: moving the alternatives into its italic note would cost
  contract-note words at 499/500. Tests: four header values with trailing text, and the reproduction end to end
  (`keel new-spec`, then `keel check-ready` on the stamp, with no A13 finding). Class: a
  relaxation; the values read as "no register" are a strict superset of 0.21.0's and every other
  value resolves to the same path, so no spec that passed on 0.21.0 can newly fail.
- **`re-anchor --by-content` names a missing repository, ref or git** (`(consumer-affecting)`:
  with no runnable git the verb now exits 0, where it exited 2). git exits 128 alike for "not a
  git repository", an unknown revision and "path does not exist in `<ref>`", and the remap read
  only `git show`'s exit status, so a spec outside any repository had every row refused with "HEAD
  does not carry that file", a fault in the setup reported as a fact about the file. A new
  `_ref_refusal` asks once per run, through `git rev-parse`, before any `git show`: outside a
  repository each row now reads "not a git repository, so there is no `<ref>` to read the cited
  line from", a ref that names no commit reads "`<ref>` does not resolve to a commit in this
  repository", and only a readable ref that lacks the file keeps "does not carry that file". A git
  that cannot run (not installed or not executable) is the same kind of refusal, "git could not
  run"; it used to raise `FileNotFoundError` through the missing-spec handler, printing a bare OS
  error with exit 2, and now exits 0 like the other refusals. `docs/cli-reference.md` names the
  three cases. Tests: outside a repository with and without the suite's empty `.git` marker, an
  unknown ref, and a git that cannot run. Class: refusal messages and that one exit code, on one
  verb's opt-in mode; no check changes, so no spec in flight can newly fail.

## [0.21.0] - 2026-10-07

New gate checks and fold-ledger structure, a handful of check relaxations, template and agent
wording from the 2026-10-06 triage, and two `keel re-anchor` fixes. Three new warnings (W8, W9,
W10) join the Definition-of-Ready reference block; the new blocking arms (the `Sibling sweep`
column, the `new-instrument:` marker, the `Anchor waivers` table) fire only when their structure
is present, and A3 and A4 are relaxed, so no spec in flight can newly fail. The one new signal on
upgrade is W1's kit-skew WARN on specs stamped 0.20.0, which is warn-only. Body budgets after
this release: directive 1,668/2,050 (unchanged); contract notes 499/500 (unchanged); agent
wrapper 540/550; Definition-of-Ready prose 942/950; reference-block maximum 61/61 (W2, unchanged).

### Added

- **`keel check-ready` warns when a newer keel has run on this machine** (SW17, 2026-10-06 triage;
  `(consumer-affecting)`: one new stdout line). A user with two copies installed (a tool install and
  the plugin's) could gate a spec with the older one and read its verdict as current. The command now
  reads the local gate ledger through the new `newest_gate_version` (int-tuple max, so 0.10.0 beats
  0.9.0; malformed rows ignored; `None` when the ledger is off, missing or unreadable: the read
  is fail-open like the write, so a permission fault never reaches the exit code) and, when the newest
  recorded version exceeds the running one, prints `WARN: keel <newest> has run on this machine;
  this is keel <running> — upgrade (uv tool upgrade keel) or run the plugin's copy` before the
  verdict. The line is about the machine, not the spec: it is not a `GateResult` warning, has no
  check letter and no ledger field, and exit codes are unchanged. The test suite gains a
  `tests/conftest.py` autouse fixture that points `KEEL_GATE_LEDGER` at a per-test file, so the
  suite no longer appends to the developer's real ledger. Class: a standing signal on one command's
  output; no check changes, so no spec in flight can newly fail.
- **`keel check-ready` warns when a criterion's grep reaches a file another section creates** (W8,
  E4a, 2026-10-06 triage). In a field report, a late section's acceptance criterion was a
  path-scoped grep that had to print nothing, over a directory in which an earlier section of the
  same wave created a render fixture. The scope grew when that section landed, and satisfying the
  criterion destroyed working data after seven pre-mortem rounds. The spec stated both halves and
  nothing joined them. W8 reads each §N criterion paragraph (A2's span) for backticked `grep`, `rg`
  or `git grep` commands, one that opens the code span or one inside a `$(…)` substitution (the
  "prints nothing" form `test -z "$(grep …)"`, read up to its closing parenthesis), and takes their
  path arguments as the scope: the first positional is the pattern unless `-e`/`-f` supplies it, a
  pipe or redirect ends the command, and a command that names no path is not a candidate. It warns when a scope is, or is a directory or glob over, a
  concept-map "to be created" path that a different section claims under A5's rule (now one
  helper, `_claims`, shared by both checks), and names the criterion's section, the scope, the path
  and the creating section. `DOR_CHECK_IDS` gains W8, so the gate ledger's probes carry it; its
  candidates are the path-scoped grep criteria. The Definition-of-Ready reference block gains a W8
  line, identical in the full and core templates (59 words, cap 61); it is a lookup line, so no
  contract-note or DoR prose is added and nothing is displaced. The adversarial corpus gains a W8
  mutant. Class: verify-when-present and warn-only, a heuristic over existing structure; exit codes
  are unchanged, so no spec in flight can newly fail.
- **An `Anchor waivers` table exempts the anchors it lists from A6** (E5b, KEEL-B20, 2026-10-06
  triage). Some anchors cannot resolve by design: the file is in a repository the gate cannot read,
  or a section of the spec itself moves the line it cites. Such evidence had to move into prose, or
  the gate failed by construction on every run. A spec may now carry a `| Anchor | Reason |` table
  under an `Anchor waivers` heading at level 2 or 3. A6 drops its violations for each anchor a row
  lists by its exact `path:line` text (the first backticked token of the Anchor cell). A row with no
  reason fails as A6 ("waiver names no reason") and exempts nothing. The block is masked before the
  A6 and A11 scans, as the fold ledger is, so a reason that cites where the referent went is not
  scanned as an anchor; each row counts as one A6 candidate. A certified spec adds the table as
  `### Anchor waivers` inside its `## Amendment`, so the certified body does not change and B2
  reports the addition as W7 (owner decision 2026-09-19). `_mask_fold_ledger` now shares one block
  walker with the new mask; its behaviour is unchanged. The full spec template gains an
  `## Anchor waivers` section with a plain paragraph and an empty table, so no italic contract-note
  words are added (499/500, unchanged) and nothing is displaced; the core template does not carry
  it. The A6 line of the Definition-of-Ready reference block is extended identically in the full
  and core templates (60 words, cap 61); it is a lookup line, so no DoR prose is added. The
  adversarial corpus gains a positive control (a reasonless row fires exactly A6) and a negative
  control (a waived sibling anchor fires nothing). Class: verify-when-present; a spec with no block
  is checked exactly as before, so no spec in flight can newly fail.
- **A fold-ledger row marked `new-instrument:` must record its grounding command** (E6a,
  2026-10-06 triage). In one field report, for four rounds running, the main defect of each round
  was one the previous fold had introduced, mostly new test mechanism written by analogy (a
  fixture root enumerated instead of derived, a helper reimplemented instead of reused), while
  the ledger confirmed every fold with a word. A row whose fold adds a new test instrument now
  opens its Confirmed cell with `new-instrument:`, and A12 requires the rest of that cell to carry
  a backticked command (a code span of two or more tokens) followed by its output. A bare word
  (`yes`, `done`), a one-token span or a command with nothing after it fails A12, and the message
  names the form `` new-instrument: `<command>` <its output> `` with an example. The marker is read
  from whichever cell begins with it, as the anchor is, and the row's anchor is still checked. The
  full spec template states the rule in a plain line under the fold-ledger note, so no italic
  contract-note words are added (499/500, unchanged) and nothing is displaced; the core template
  is untouched. The A12 line of the Definition-of-Ready reference block is unchanged (60 words,
  cap 61), so the arm is documented in the template and the gate's message only. The adversarial
  corpus gains a positive control (FM-1 confirmed by `new-instrument: yes` fires exactly A12) and
  a negative control (the same row with its command and output fires nothing). Class:
  verify-when-present; the marker is new, so a ledger without it is checked exactly as before and
  no spec in flight can newly fail.
- **The fold ledger gains a `Sibling sweep` column, checked by A12** (SW13, 2026-09-26 and
  2026-10-06 triages; `(consumer-affecting)`: a spec scaffolded from the template now carries the
  column, and A12 holds every row to it). A fold changes one statement of a fact and leaves the
  fact's other statements as they were. In one field report a spec stated one fact in five places,
  each fold updated one of them, and every blocking finding of rounds 2 to 4 was created by the
  previous fold. The directive's prose rule to sweep the artifact for siblings was already shipped
  and the class recurred in three reports, so the rule moves to the ledger row, which every fold
  writes. The ledger header in the full and core spec templates becomes
  `| Finding | Target section | artifact:line | Confirmed | Sibling sweep |`. The cell holds the
  command run over the fact's other statements and the lines it changed, or `none`. When a
  ledger's header names a `Sibling sweep` column (in any position, any case), A12 fails a row whose
  cell there is empty, a bare dash, or missing because the row stops short of the column; `none`
  or any other content passes. The column is found by its header name, as the target section is,
  so the target-section read and the column-break rule are unchanged, and a test holds each with
  the column present. The full template states the cell's content in a plain line under the E6a
  line, so no italic contract-note words are added (499/500, unchanged); the core template takes
  the header only. The A12 line of the Definition-of-Ready reference block states the rule
  ("an empty `Sibling sweep` cell fails (`none` passes)"), identically in the full and core sheets,
  and measures 59 words (was 60, cap 61) because it displaces words in the same line: "when a
  `### Fold ledger` sub-table is present:" becomes "each `### Fold ledger` row:", "— or
  `artifact:lo-hi` —" becomes "(or `artifact:lo-hi`)", and "read from whichever cell IS one"
  becomes "in any cell". The adversarial corpus gains a positive control (the clean ledger
  rewritten with the column and one empty cell fires exactly A12) and a negative control (every
  cell filled fires nothing); the E6a template test's row gains the fifth cell. Class:
  verify-when-present; a ledger without the column, the three- and four-column legacy shapes
  included, is checked exactly as before, so no spec in flight can newly fail.
- **The spec-template gains an `### Amendment review` subsection** (SW10, 2026-10-06 triage).
  After a spec is certified, post-certification changes land in an `## Amendment` section
  following the release discipline. An `### Amendment review — <date>, round <N>` subsection
  inside `## Pre-mortem certification` records when a reviewer certifies an amendment round.
  The subsection follows the Series review pattern: `- **Amendment reviewer:**`,
  `- **Amendment verdict:**`, `- **Amendment artifact:**`, and `- **Edits sections:**` (the
  sections edited after the pass, if any). Guidance is in field placeholders; the latest dated
  subsection supersedes earlier ones. The addition is part of the Pre-mortem certification section,
  which `spec_hash` excludes, so `spec_hash` is unchanged and amendments remain tamper-evident.
  Tests verify adding the filled subsection leaves the canonical hash and the B1 Verdict scan
  unchanged, and B2/decompose-check fields are not picked up from the new subsection. No contract-note
  prose is added (499/500, unchanged); the core template is untouched. Class: a template-only
  subsection; no check changes, no parser changes, so no spec in flight can newly fail.
- **The spec-template records how a verdict was reached; B1 echoes it** (E7a, SW23, E7c, 2026-10-06
  triage). A CONDITIONAL-CERTIFY or a not-CERTIFIED verdict said nothing about whether a blind round
  produced it, the operator closed it, an external oracle accepted it or the review was waived, so a
  reader of the spec could not tell. The full template gains `- **Verdict source:**` after the
  Verdict line, with the placeholder values `blind-round | operator-close | operator-stop |
  oracle-accepted: <oracle> | waived: <argument>`, and an optional `- **State reviewed:**` line
  (`as-design | as-built at <commit>`), one per round, in the certification block and in each
  Amendment review. `check-ready` reads the source with the same field parser as the other
  certification lines and appends `(verdict source: <value>)` to the CONDITIONAL-CERTIFY WARN and to
  the not-CERTIFIED B1 violation. The value is echoed, not validated: an unknown value is repeated,
  never rejected, and verdict tokens, pass and fail and the one-Verdict-line rule are unchanged (the
  label does not match the verdict-line scan). `oracle-accepted` and `waived` are record-only: a
  NEEDS-REVISION spec carrying either still fails B1, and the message now names the recorded reason.
  Whether either should ever pass is left as no. Guidance is in placeholder text on list lines, not
  italic notes, so the contract notes stay at 499/500 and nothing is displaced; the core template is
  untouched. Class: verify-when-present, an optional field that only adds text to messages that
  already fire, so no spec in flight can newly fail.
- **`keel check-ready` quotes each open condition of a CONDITIONAL-CERTIFY** (W9, Q5a, KEEL-B15,
  2026-10-06 triage). In a field report, an operator-accepted CONDITIONAL-CERTIFY named a condition
  that gated a later section, the condition was still open when that section's work began, and
  the gate printed only B1's conditional WARN, which names the Operator but no condition. The full
  spec template gains a `### Conditions` subsection after `### Fold ledger`, which stays the first
  table of the certification, with the table `| Gates | Condition | Status | Evidence |`: Gates is
  the §N or commit the condition must clear before, Status is `open`, `met` or `waived`, and
  Evidence is what discharged it. When the verdict head is CONDITIONAL-CERTIFY, W9 warns once per
  row whose Status does not lead with `met` or `waived`, and quotes the row verbatim; an empty
  Status, or a row that stops before the column, counts as open. The Status column is found by its
  header name. With every row met or waived only B1's WARN prints, and a spec without the table,
  any other verdict and `--structure-only` leave W9 silent. The table sits inside the
  certification section, which `spec_hash` excludes, so recording a discharge does not move the
  hash. The pre-mortem directive's `conditions:` list is untouched. `DOR_CHECK_IDS` gains W9, so
  the gate ledger's probes carry it; its candidates are the rows under a CONDITIONAL-CERTIFY.
  `_first_table_rows` now reads through a new `_first_table_lines`, which keeps rows as written;
  the ledger parse is unchanged. The template states the columns in a plain paragraph, so no
  italic contract-note words are added (499/500, unchanged) and nothing is displaced; the core
  template is untouched. The Definition-of-Ready reference block gains a W9 line, identical in the
  full and core templates (54 words, cap 61); it is a lookup line, so no DoR prose is added
  (942/950, unchanged). The adversarial corpus gains a mutant that makes the clean spec
  CONDITIONAL-CERTIFY with an Operator and one open condition row; it fires exactly B1 and W9,
  because B1's conditional WARN is inherent to the verdict. Class: verify-when-present and
  warn-only; the table is new, so a spec without it is checked exactly as before, exit codes are
  unchanged, and no spec in flight can newly fail.
- **`keel check-ready` warns when the certification's Base commit has left HEAD's history** (W10,
  Q5b, KEEL-B15, 2026-10-06 triage; `(consumer-affecting)`: when a Base is recorded, check-ready now
  runs `git` in the spec's repository). A rebase, a reset or a force-push can move a branch away
  from the state a pre-mortem pass reviewed while the spec still reads certified, and B2's spec
  hash cannot see it, because the spec did not change. The full spec template gains
  `- **Base:** <the commit the pass reviewed, as a SHA; ...>` in the certification block, after
  State reviewed. When the field's leading token is a hex SHA of 7 to 64 digits and the spec sits
  in a git repository, W10 warns, naming the commit, when that commit is not an ancestor of HEAD
  (`git merge-base --is-ancestor` exits 1) or does not resolve there (`git rev-parse --verify
  --quiet` exits 1: history was rewritten and the commit is gone, or it was never fetched). A
  placeholder, a ref name, no field, a spec outside any repository and `--structure-only` leave
  W10 silent and uncounted. git missing, an OSError, a timeout (5 seconds per call) or any other
  exit, such as 128 from a `.git` that git cannot read, is silent too: the check fails open. These
  are the gate's first subprocess calls, kept in one helper, `_base_outside_head`, whose docstring
  says so; the gate was otherwise a pure function of the files it reads (the "pure core" comment
  in `cli.py`), and commit ancestry cannot be read from files. The plan named a single
  `merge-base` call that read exit 128 as "does not resolve"; git also exits 128 for a `.git` it
  cannot read, which the suite's own fixtures create, so a `rev-parse` call first tells the two
  apart. The kit-version half of the row is not built: the header `Kit:` stamp that W1 compares
  with the running gate is already the recorded-versus-serving kit comparison, and W1 deliberately
  ignores a patch difference. `DOR_CHECK_IDS` gains W10; its candidates are a recorded SHA in a
  spec a repository holds. The Definition-of-Ready reference block gains a W10 line, identical in
  the full and core templates (59 words, cap 61); it is a lookup line, so no DoR prose is added
  (942/950, unchanged). The template line is a field placeholder, not an italic note, so the
  contract notes stay at 499/500 and nothing is displaced; the core template is untouched. The
  adversarial corpus stages plain directories, not repositories, so W10 joins A3 as a named
  exception in the coverage assertion, and its positive control lives in
  `tests/test_check_ready.py` with a temporary repository: an ancestor is silent, a commit left
  behind by `git reset --hard` and a new commit warns, and an unknown SHA warns, while no
  repository, no field, a placeholder, an empty `.git` and a git that cannot run are silent.
  Class: verify-when-present and warn-only; the field is new, so a spec without it is checked
  exactly as before, exit codes are unchanged, and no spec in flight can newly fail.
- **The spec-template's Context section asks for consumed library guides** (D1e, KEEL-B56).
  A spec that consumes a library which publishes a consumer-facing guide (a walkthrough, user
  manual, or operator reference) should cite it in the Context. The full spec template gains a
  plain instruction line after the existing "Why this work, and what it builds on" placeholder:
  "Each consumed library with a consumer-facing guide: link it here; source reading verifies the
  mechanism, not replaces it." Cites the guide before diving into source. The line is plain text,
  not an italic note, so contract notes stay at 499/500 and nothing is displaced; the core template
  is untouched. Template tests green. Class: a template-only addition; no check or parser changes,
  so no spec in flight can newly fail.
- **The Definition-of-Done's red-companion item documents dictated disclosure commands** (E4b,
  2026-10-06 triage). The DoD item that enforces red companions has been extended to state that
  when a spec dictates a disclosure, the disclosure must carry the command that established it,
  and the PR should paste that command's output. This ensures that readers can verify how the
  disclosed facts were derived. Template-only change; no logic, no check changes, so no spec in
  flight can newly fail.
- **The data-pipeline design sheet names producers, consumers, and output shape** (SW11, Q7e,
  2026-10-06 triage). The design sheet for `Profile: data-pipeline` specs gains three author-filled
  fields: 'Producers and pinned literals (measured)' (each producer writing what the spec governs,
  each gate pinning a count or literal over it, with command and output), 'Heaviest downstream
  consumer's suite' (the consumer whose tests gate the change, not only the library's own), and
  'Output shape a consumer reads' (columns the frozen contract pins, passthroughs included). A
  matching reviewer item, 'Heaviest downstream consumer's tests gate the change' (the reviewer names
  the consumer's test suite gating the load, and reviews output-shape coverage), is added to the
  reviewer's items (Definition of Ready, Part B) in `pre-mortem-profiles.md`. Template-only
  addition; no check or parser changes, so no spec in flight can newly fail.
- **The measurement profile adds a bounded pilot and a no-verdict decision rule** (Q7c, KEEL-B12,
  2026-10-06 triage). The measurement design sheet gains two author-filled fields: 'Bounded real
  pilot' (a minimal real deployment before the full paid run; every arm produces well-formed,
  non-degenerate output; the smallest footprint that tests all arms) and 'Decision rule — no
  verdict' (when no arm discriminates on any criterion, specify the decision boundary that makes it
  a no-verdict rather than a null). Two matching reviewer items are added to the reviewer's items
  (Definition of Ready, Part B) in `pre-mortem-profiles.md`: one certifies a bounded pilot ran all
  arms before the paid run with well-formed output; another certifies the decision rule
  distinguishes no-verdict from each null and states the exact boundary. The power precheck (Reps /
  power & MEWD) remains unchanged. Template-only addition; no check or parser changes, so no spec in
  flight can newly fail.
- **Reviewer's returned message opens with the save instruction** (SW12, 2026-10-06 triage). The
  pre-mortem agent wrapper rewrites the output invariant for B2 (the returned artifact that the
  caller saves verbatim). The message's first line is now the save path
  (`<spec-stem>.premortem.md`, or `-r<N>` for a later round), and its second line tells the
  receiver to stamp `keel spec-hash <spec>` into the saved file's header after the last fold the
  pass read and before editing the spec: a spec edited first would leave B2 comparing against a
  revision the reviewer never read. A missing directive-file report, which the agent names when the
  template is unreachable, moves from the first line to the third, after the two fixed lines. The
  agent wrapper's word budget measures 540 (cap 550; was 499). The output-contract bullet grows
  from 13 to 54 words and displaces only the parenthetical "(`<spec-stem>.premortem.md`, B2)",
  which becomes "(B2)" with the path moved into the new sentences, and the word "first" in the
  missing-directive line, which becomes "third". Tests add `.premortem.md` and `keel spec-hash` to
  the output-contract tokens and pin the three line positions and the words "before editing the
  spec". The template file `pre-mortem-prompt.md` is unchanged. Class: output contract only; no
  prompt, template, or check changes, so no spec in flight can newly fail.

### Changed

- **Review checklist sharpens re-review and test adequacy** (SW9, Q7d, 2026-10-06 triage). The
  Correctness item now distinguishes initial review (does what the acceptance criterion says) from
  re-review after REQUEST_CHANGES (every instance of the flagged defect class is gone, not only the
  cited line). The Tests item keeps its first line and the clause "tests assert behavior, not
  implementation", and adds the question whether the test would fail if the load-bearing predicate
  were subtly wrong and, for a registry or allow-list, the instruction to derive the set from spec
  and assert equality, not membership. Both are rewrites of existing items with no new item added;
  the count remains 10. The template has external consumers (sibling projects resolve pointers to
  these lines): the Correctness item is not among the lines `tests/test_consumed_lines.py` pins, and
  the Tests item's pinned first line is byte-identical, so no consumer pointer moves. The test suite gains
  a needle assertion for each rewrite and a pin on the item count (exactly 10 `- [ ]` items).
  Class: documentation and process clarification; no new checks, so no spec in flight can newly fail.
- **W5 names a declared body amendment** (E7b, 2026-10-06 triage). The method has no form for
  editing a certified body, so a post-certification edit surfaced as the generic "certified against
  an earlier revision" W5, the same text an accidental drift gets. When the hash mismatch is not
  W7's (removing the amendments does not reproduce the recorded hash) and an `## Amendment` span, or
  the latest `### Amendment review` subsection of the certification (the field the spec template
  carries, see SW10), carries a `- **Edits sections:** §N, …` line, W5 now says the hash changed by
  a declared amendment editing those sections, that the reviewer has not seen them as edited, and
  that the declaration is recorded, not verified. With no such line the W5 text is unchanged, an
  operator-accepted CONDITIONAL-CERTIFY keeps its suffix, and the letter stays W5 so ledger counts
  keep their meaning. W7's "certified content intact" stays the only claim the gate recomputes.
  Class: a message branch inside an existing warning; no check changes and exit codes are unchanged,
  so no spec in flight can newly fail. No template or contract-note prose is added.
- **A8's rejection names the fence form** (E2b, 2026-10-06 triage; absorbs D1d). The message for a
  dangling `§N` offered a cue before the glyph or backticks, both of which alter a verbatim quote
  that carries another document's section number. It now also says such a quote goes in a fenced
  block, which the gate masks before every check. Class: a message-string extension on one
  existing check; detection is unchanged, so no spec in flight can newly fail.
- **`keel re-anchor --body` refuses a certified spec** (SW5, same triage; `(consumer-affecting)`:
  the verb gains exit 2). `--body` rewrites prose anchors, which are content the certification hash
  covers, and drift after certification goes through an `## Amendment` (owner decision
  2026-09-19). A spec whose `## Pre-mortem certification` records a CERTIFIED or
  CONDITIONAL-CERTIFY verdict — the predicate W2 already reads — now gets a what/why/fix error and
  exit 2, the "not runnable as asked" code, before anything is read for writing, in `--check` and
  `--by-content` modes too. The fix it names is the ledger-only run (no `--body`), which leaves the
  hash unmoved. On an uncertified spec `--body` repoints and prints its NOTE as before. Class: a
  refusal added to one verb's opt-in flag; no check changes, so no spec in flight can newly fail.
- **A3 no longer fires on a TODO followed by a word** (E2e, 2026-10-06 triage). The scan matched
  the word `TODO` anywhere, so a Portuguese sentence such as "TODO o sistema usa o widget" failed a
  spec as an unfinished placeholder. The relaxation is exactly this: `TODO` passes when a word
  follows it on the same line (the pattern is `\bTODO\b(?![ \t]+\w)`), except after `#`, where
  `# TODO` fires whatever follows. Everything else still fires: `TODO:`, `TODO(`, a field value
  such as `- **Owner:** TODO`, a task item `- [ ] TODO`, `TODO.` ending a sentence, and the token
  alone as a line, list item, table cell or code span (so a backticked legacy `TODO` still fires,
  as in 0.13.0). `TBD`, `FIXME` and `???` are unchanged, the scan still reads the fence-masked
  line, and a fenced `# TODO` stays masked. The A3 line of the Definition-of-Ready reference block
  is rewritten identically in the full and core templates (56 words, cap 61); it is a lookup line,
  so no contract-note or DoR prose is added and nothing is displaced. Class: a relaxation; the new
  match set is a subset of the old one, so nothing that passed before can fail now and no spec in
  flight can newly fail.
- **A4 keys on (section, repository) when the manifest has a `Repo` column** (E3c, 2026-10-06
  triage). In a programme spread over several repositories, a section whose change lands in two of
  them needs one PR in each, and A4 failed the second row as "not a bijection", so the manifest
  could not record the split. A manifest may now carry an optional `Repo` (or `Repository`, any
  case) column; the header and its cells are read without markdown emphasis or backticks, so
  `**Repo**` is the column and `` `a` `` is repository `a`. When it does, A4 counts coverage per
  section and repo cell: a section may take one row per repository, the same section twice in one
  repository still fails as "not a bijection" (the message now names the repository), and every
  section still needs at least one row. A blank repo cell counts as one more repository, distinct
  from every named one, because it may mean the spec's own repository and the gate cannot tell:
  §2 in repo `a` plus §2 with a blank cell passes, and two blank cells for §2 fail. A manifest
  without the column, a `Wave` column alone included, is checked exactly as before. The full spec
  template names the optional `Repo` and `Wave` columns in
  a plain paragraph under the manifest (the gate does not read `Wave`), so no italic contract-note
  words are added (499/500, unchanged) and nothing is displaced; the core template is untouched.
  The A4 line of the Definition-of-Ready reference block is extended identically in the full and
  core templates (39 words, cap 61); it is a lookup line, so no DoR prose is added. Not built: the
  triage acceptance "a section spanning two repositories with one row fails" needs a per-section
  repository declaration that the template does not carry, so the gate has no source for which
  repositories a section spans; that hole stays with the Definition-of-Ready's Part B review (row
  E3d). Class: a relaxation; with a `Repo` column the failure set is a subset of the old one, so
  nothing that passed before can fail now and no spec in flight can newly fail.
- **Definition-of-Ready clarifies the certified spec's lifetime and adds Part B item for gate
  command coverage** (Q4b, E3d, 2026-10-06 triage). A prose restatement of the Part A reference
  block is deleted from both the full and core templates (34 words: "A prose restatement of that
  block used to sit here; it was a lossy paraphrase of the same facts, and a reader who trusted it
  over the block trusted the older of two copies."). On new lines in the full sheet only, the
  Definition-of-Ready now states the certified spec's lifetime: certified spec anchors describe the
  tree at certification, and from PR01 the DoD gates take over the certified state. A Part B
  checklist item is added: every repository named in the manifest's `Repo` column has its gate
  commands in the spec's Gate commands section. The DoR prose measures 942 words (cap 950); across
  this release it nets +7 from 935, all in `definition-of-ready.md`: the 34 deleted words are offset
  by the lifetime sentence and the Part B item. (The reviewer items SW11 and Q7c add live in
  `pre-mortem-profiles.md`, which the DoR prose count does not include.) The Definition-of-Ready
  reference block is unchanged, so it remains identical in the full and core templates. Class:
  documentation and process clarification; no new checks, so no spec in flight can newly fail.
- **Reflection-triage procedure gains in-repo mode and family-aware promotions** (E11c, Q8a,
  2026-10-06 triage). The Inputs section now documents the method's own feedback intake
  (`docs/feedback/` in the method repo) for in-repo mode, where the method maintains its own
  feedback. Step 4 is rewritten to state that a promotion declares its family (the class of fixes
  it belongs to) and names and audits or schedules existing members of that family. Step 5's
  landing prose becomes three states: targets editable in-context (the method repo or project-bound
  copies), targets out of reach (handoff to the method's feedback intake), and a pass over the
  method's own inbox (in-repo mode, where the pass ends at the triage document and the release
  process lands its rows in the method's backlog or CHANGELOG). The handoff H1 rule that prohibits an H1 beginning
  `# Triage —` is preserved intact. Template-only changes; no check or parser changes, so no spec
  in flight can newly fail.

### Fixed

- **`keel re-anchor` leaves a correct anchor alone** (SW2, 2026-10-06 triage). A ledger row that
  quotes the line it cites carries its own snippet, so the snippet sat on two lines of the spec and
  the pass refused the row as "on no line, or on several" — `--check` printed the refusal for an
  anchor that was right. The claimed line is now tested first, by the window test A12 applies and
  before the snippet's strength, and an anchor whose snippet is still there is kept even when the
  snippet also appears elsewhere or is too short to repair from. When the anchor cites the spec
  itself, the citing row is excluded from the search, so a moved target is repointed to the target
  and never to the row. Class: a repair that refuses and rewrites less; no check changes, so no spec
  in flight can newly fail.
- **`keel re-anchor` preserves the spec's line endings** (SW3, same triage). The spec was read with
  universal newlines and written back with the platform's, so an LF spec re-anchored on Windows
  came back with every line CRLF. The pass now reads and writes with `newline=''`, so only the
  repointed lines differ. The shared reader `_read_spec_text` gains an optional `newline` keyword;
  its default is the old read, so check-ready results, the anchor regexes and `spec-hash` are
  untouched.
- **`keel check-ready` docs clarify when a bare command is equivalent** (SW16, same triage).
  The command docs said a persistent `keel` on PATH is equivalent to the `uvx` form, but this
  holds only when the tool's version matches the plugin's. The docs now state the equivalence
  condition and name the upgrade path. Class: a documentation correction; no code or check changes.

## [0.20.0] - 2026-09-13

The method gated the spec and had no gate on the artifact that actually runs. It has one now — and
it is paid for by the other row: the domain lenses leave the always-on pre-mortem directive for the
profile sheet a spec's `Profile:` header already selects, so the body every pass is dispatched with
drops from **2,005 to 1,668 words**. Both rows come from the 2026-09-13 triage (E11b, E3a); the
second is the only row in that corpus backed by a controlled measurement — ten reviewers over a
generated series returned 16 BLOCKER, 18 MAJOR and 14 MINOR findings for 17% of one pre-mortem
round, three of them structural defects that 8.4M tokens across seven spec rounds could not reach,
because they were defects in an artifact no phase read.

### Added

- **`keel decompose-check <spec>`** (consumer-affecting) — the Decompose phase's exit gate, at the
  3→4 boundary.
  **D1** holds the record (a named non-author reviewer, a terminal verdict, a saved artifact) and
  **D2** holds the artifact to it (it exists, it is a saved pass, its `PREMORTEM-VERDICT:` agrees):
  B1/B2's shape, one boundary later, over the artifact the DoR gate structurally cannot see. It is
  a **second gate rather than four more Part-A checks** because the DoR sheet fixes the boundary —
  `check-ready` is the exit gate of Specify and the entry gate of Decompose, so when it runs the
  decomposition does not exist yet, and a DoR check over it could only fire on every well-formed
  spec in the method. It does **not** read the series file: the DAG's format belongs to the
  orchestrator that runs it (ADR-0003), so the method gates the review's record and the reviewer
  names what it read inside the saved pass. A spec declaring `Kind: single-change` or
  `Phases: … (Decompose: skipped)` crosses no such boundary: the gate passes with no applicable
  check, which reads as `n/a` and never as a clean run.
- **A `### Series review` block in the spec template**, inside `## Pre-mortem certification` and
  deliberately so — that span is the one `spec_hash` removes, so recording the series verdict
  cannot move the hash the design pass was certified against. A gate whose own record invalidated
  a neighbouring certification is the W2 trap, where the gate's advice defeated the gate. Its
  labels are prefixed (`Series verdict:`, never a second `Verdict:`) so B1 still reads exactly one
  Verdict line and neither check can pick up the other's field.
- **The decompose gate's positive-control corpus** (`tests/test_decompose_check.py`): one record
  that fires nothing plus one minimal edit per check, asserted by set equality. It lives with the
  gate rather than in `tests/fixtures/adversarial/`, because every fixture there is scored by
  `check_spec_ready`, which does not run these checks — the adversarial corpus's coverage
  assertion is now scoped to the DoR catalogue for the same reason, and a new DoR letter is still
  mandatory there.
- **The directive selects its own profile sheet.** Four lines of the always-on block read the
  header's `Profile:` and load that sheet of `pre-mortem-profiles.md`, applying its items as
  directives of the pass. `test_templates_valid` holds the profiles A14 accepts and the sheets
  that exist to **set equality**, so a lens cannot be selected by memory and a sheet cannot go
  unreferenced — the half that makes the move below safe. A `code` spec selects nothing and pays
  for nothing.

### Changed

- **The domain lenses leave the always-on directive** (KEEL-B10, "partly shipped" since 0.15.0).
  The baseline-expectation sentence, instrument defeatability, experimental-design validity, the
  measured-unit causal path and the four-probe table are **deleted** from `pre-mortem-prompt.md`;
  the profile sheet's reviewer items already restated all but the probe table, so the deletion
  ends a second home rather than moving one. The sheet gains that table under "Which probe fired",
  the causal path's grep-is-both-a-defeat-and-a-side-channel clause, and one line stating that a
  sheet's items ARE the pass's directives for a spec of that profile. `test_premortem_agent` now
  asserts one home per clause across all three bodies, in both directions.
  **What this does not do:** it frees 337 words and lifts no gate. CONTRIBUTING holds *net-new*
  directive prose behind KEEL-B09's unrun adjudication, and headroom was never that gate's
  question — the nine directive rows parked behind it are parked still, and the four parked in the
  DoR sheet and the spec-template's notes were never behind it at all. What changes is that a
  displacing rewrite, which B09 does not gate, no longer has to be word-for-word neutral to fit.
- **The Decompose phase's exit gate, in doctrine and the phases reference.** The SERIES pass stops
  being an operating note scaled by blast radius and becomes the gate that closes phase 3, reading
  the GENERATED series against the spec. Blast-radius scaling is what made it optional, and a
  review a wave decides it does not need is a review nothing runs — this repository's own
  most-repeated finding, recorded about a verb that shipped and that nothing invoked. The round
  economy is untouched: it sizes what happens inside a pass, not whether the pass runs.
- **KEEL-B58 is not superseded by it**, and the backlog row now says why in full: the two read
  different artifacts at different boundaries and neither can return the other's findings. The
  decompose gate reads the generated series before execution and asks whether this DAG will build
  what the spec says; B58 reads integrated diffs and gate results afterwards and asks whether the
  gates that went green certified anything. The decompose gate is mandatory because it is cheap and
  preventive; B58 stays optional and held, buying its findings at the late end of the
  cost-of-defect curve.
- **The check catalogue is two catalogues** (`DOR_CHECK_IDS`, `DECOMPOSE_CHECK_IDS`, with
  `CHECK_IDS` their union). Each gate's reference block, candidate counts and positive controls are
  per gate; folding the D-letters into the DoR sheet would have put a check in a contract that
  never runs it. `gate-health` reads the DoR catalogue, which is what the ledger holds.
- **`/keel-premortem` and the bundled agent name the series as a subject.** The command carries the
  SERIES dispatch, the save path (`<spec-stem>.series-premortem.md`) and the gate to run; the agent's
  task names the artifact under review instead of assuming the spec. What the pass should attack in
  a series is not restated in either — the directive's SERIES-pass checklist has owned it since
  0.7.0.
- **Prose displacements, per the body-budget rule.** The agent wrapper (484 → 499 of 550) displaces
  its failure-mode illustration — "the refactor broke something, scope sprawled, or the result was
  incoherent across PRs" — which is the directive's sentence, carried twice. The spec template
  gains **no** contract note for the new block (its notes stand at 499 of 500): the grammar lives
  in D1's rejection, which is where the field reads it, and six rejections were rewritten for that
  reason one release ago.

### Known gaps, named

- `decompose-check` appends nothing to the hit-rate ledger. Its `mode` is a closed enum over the
  DoR gate's two modes, so a third is a schema bump that belongs with the next ledger change; until
  then D1/D2 have no fire rate and `gate-health` says so by listing the DoR catalogue only.
- Nothing yet asserts that the series reviewer differs from the spec's reviewer. D1 requires a
  named reviewer, as B1 does, and the same residual trust is named rather than hidden (ADR-0002).

## [0.19.0] - 2026-09-13

The fold ledger's row says which section the fold went into, and the gate now reads it. A12
resolved the coordinate and stopped there, so a row naming `§1` passed while its anchor sat on a
blank line, on a heading, or three sections away — two programmes measured the consequence (8 of
35 rows wrong, then 90 of 125) while `check-ready` printed `OK`, and both repaired it with a
throwaway difflib script, because `re-anchor`'s snippet-driven repair needs a snippet the shipped
template calls optional. Both halves close here: detection in A12, repair in a second re-anchor
strategy that reads the tree instead of the snippet. Four smaller field rows ride with them — the
messages that name what is wrong and never the shape they want, a verdict that could not name the
copy that produced it, a build twin that resolved as if it were source, and the release loop's
nine hand edits.

### Added

- **A12 asserts where the row says the fold landed** (`check_ready.py`, `_ledger_landing`). A
  fold-ledger row's confirmation must resolve onto a NON-BLANK line — true of any target file — and,
  when it points into the spec that carries the ledger and the row names a `§N`, must land inside
  that section, with the failure naming the section it actually landed in. Both halves of the
  assertion were already in the module (`_split_top_sections`, `_section_id`) and the row has
  carried its own `Target section` cell since 0.5.0; nothing read it. A row naming no `§N` makes no
  claim and stays silent (verify-when-present), and a `§N` the spec does not declare remains A8's
  dangling reference. **A section's own heading line counts as inside it**: run against this
  repository's own design specs, the rule accused three of them of a failure they do not have —
  their ledgers anchor every row at the heading of the section that row names, deliberately and
  consistently — and a check whose fires include its author's own convention reports nothing. The
  same run found two rows that ARE wrong (a 0.13.0 row confirmed against a blank `README.md:5`, and
  one whose own text reads "misattributed retirement to §11" landing outside every numbered
  section) plus six historical anchors into files that have moved since; `docs/design/` is
  maintainer-local (ADR-0012), no gate runs over it, and those records are left as the certified
  history they are rather than edited under their own hashes.
- **`keel re-anchor <spec> --by-content <git-ref>`** (`reanchor.py`, `docs/cli-reference.md`): the
  repair for the rows the template actually emits. Instead of locating a row by its optional
  snippet, it reads the line the anchor cited AS OF that ref and repoints to wherever that content
  sits now — so an unbackticked, snippet-less confirmation cell is repairable, and a range moves
  both ends, which the snippet strategy refuses by construction. The refusals stay the boundary: a
  line inside a hunk changed or deleted since the ref is reported by name and left alone, as is a
  row whose snippet would no longer match the line its content moved to. Ledger-only by default,
  so the certified hash does not move.
- **`scripts/bump_version.py <x.y.z>`**, which writes every version site from `VERSION_SITES` —
  the registry that now lives inside the consistency test that enforces it, so the bump and the
  gate cannot hold different lists. `src/keel/templates/core/spec-template.md` joins that registry
  as its eighth site: it was enforced only by `test_core_variants`, where a stale stamp fails as a
  strict-subset error whose message says nothing about versions. The newest CHANGELOG heading and
  `uv.lock` are reported, never written — rewriting the heading's number would rename the previous
  release, and the lock is regenerated by `uv lock`.
- **Two adversarial-corpus mutants for the new A12 arm** (`A12-blank-line-confirmation`,
  `A12-row-lands-in-another-section`), each a one-edit delta firing exactly A12.

### Changed

- **`check-ready` prints one summary line on both exit paths** (consumer-affecting)
  (`cli.py:_emit`): `keel <version> — N checks applicable, M fired`. Two plugin caches were live on
  one machine and no keel output distinguished them; a session ran 0.18.0 by `uvx` while 0.18.1 was
  installed and reconstructed that fact from paths afterwards, filing a finding whose premise was
  false. The counts answer the other half: an `OK` from a gate with three applicable checks read
  exactly like an `OK` from a thorough one. A gate that reports no probes still names the version.
- **Six rejections print the grammar they parse**, instead of only what was wrong with what they
  read: B1's Operator (`- **Operator:** <name>` on its own line, the label carrying no
  parenthesis — the trap that made a well-formed record invisible), B1's Verdict and Reviewer
  lines, B2's `PREMORTEM-VERDICT: CERTIFIED` artifact line, A12's ledger row shape, A5's
  concept→module header (`| Concept | Module / file |`, named on the row that can be a header,
  since a header missing one of the two words is read as data and fails as "the word Module is not
  a path"), and W1's kit stamp (a bare `x.y.z`; a `v` prefix reads as no stamp at all). Six field
  grammars were discovered by iteration in one rite, each costing its own run-read-fix cycle.
- **Build-output trees join the refusal class vendored trees already occupied** (`_COPY_TREES`,
  formerly `_VENDOR_DIRS`): `target/`, `build/`, `dist/` and `_build/`. A dbt seed's compiled
  `target/run/…` twin resolved by unique basename and passed as a WARN — a file nobody edits,
  uniquely matched, and always the wrong answer. Same message, widened to name a generated copy as
  well as a vendored one.
- **The version-consistency test names every disagreeing site in one message**, rather than the
  first assertion that happens to fire. A patch bump was measured at five rounds of
  run-test/read-failure/fix-one-site; the message now carries the whole disagreement, including a
  site whose pattern matched nothing at all.
- **Prose displacements, per the body-budget rule.** The DoR reference block's A12 line (60 of its
  61-word cap) states the landing rule by displacing "rather than a fixed column" and compressing
  "a row wider than its own header is a column break and fails as one"; its W3 line names the
  build-output tree. The spec-template's fold-ledger note (contract notes at 499 of 500) states the
  same rule by displacing "recorded against a real line, not that it is right" and "Header only and
  A12 dozes" — the second is already carried by R1's own reference line. CONTRIBUTING's release
  paragraph is rewritten around the script rather than the hand list.

## [0.18.1] - 2026-09-05

The series skeleton says it is a walked mirror site, and gains the tripwire that can
actually fire on it. KEEL-B44.

### Added

- **A template test rejecting an api model id in any `tier` field**
  (`test_skeleton_holds_no_api_model_id_in_a_tier_field`). The existing test pins the
  two family-name examples that exist; this one catches the failure that happens —
  a hand pastes a resolved lineup in and the skeleton quietly becomes a mirror with a
  shelf life. It is the only tripwire that *can* fire here, because a lineup refresh
  greps for outgoing model ids and this file, by decision, contains none to find.
  Proved able to fail before it shipped.

### Changed

- **`series-toml-skeleton.md` records its mirror status** under "Tier vocabulary",
  where the family-name decision is already explained, and settles a
  misregistration: `all_opus_baseline_usd` in `[budget]` is a **field name**, not a
  tier value. The operator's mirror table had listed it as a third tier example, so a
  walk would have looked for a lineup value where a schema key lives. A refresh never
  edits it; renaming it is a `(consumer-affecting)` change for every consumer reading
  the block.

## [0.18.0] - 2026-08-29

The rest of the delivery wave, and the correction of its release record. Wave 4 landed as a
stack of six PRs appending to one release section, and v0.17.0 was tagged mid-stack at the
section-cut commit — so most of the machines that section described were not in the tag that
named them. This release ships them under their own heading, and turns the incident into
standing checks, each named with what it actually covers: the section lock is the one that
catches this incident's shape (a released section's entries changing after its tag exists);
the annotated-tag rule makes a tag's own timing recoverable; the version arm catches the
adjacent slip of a release cut that fails to move the newest heading forward; and the
stub-claim guard catches the docs drift the same wave shipped (three docs still calling the
built `bind-check` a stub).

### Added

- **`keel bind-check` is built, and `check_budget_drift` is not** (consumer-affecting)
  (ADR-0018, `bindings.py`). ADR-0003 deferred both "until a real failure demands it", and
  deferral was the live state for fourteen releases. Two field failures now meet that
  condition, both the same shape — the binding
  sheet answers when asked and never fires: a phase with a six-plus-PR blast radius across three
  repositories was specified with no Definition-of-Ready and no pre-mortem and nothing accused
  ("the bindings sheet lived in a fourth repository and is read by no mechanism at phase start"),
  and the executor was left to a conditional the session resolved by what was already in context.
  The binding column is resolved by **header** — `This project` when the table has one, else the
  last column — because the sheets that exist are three-, four- and two-column and a positional
  rule reads a worked example as a binding. **Three states, not two**: an empty cell fails, and
  `not bound — <reason>` WARNs, which is the declared idiom this repo's own sheet uses for three
  slots. An emptiness-only predicate would have failed the blank scaffold and PASSED the one real
  record — the exact inverse. Findings carry no check letter, and ADR-0018 records why: `CHECK_IDS`
  is the spec gate's catalogue, and the corpus that would have to control a new letter stages
  specs. `check_budget_drift` stays stubbed; no failure cites it and its backlog disposition is
  removal.
- **`keel survey <dir>`** (`src/keel/survey.py`): the phase-boundary sweep — which spec-shaped
  documents in a design directory carry no certification? `check-ready` cannot answer it (it gates
  one spec, and its 0/1/2 contract is pinned), so this is its own verb. **Spec-shaped** is stated
  rather than implied — a numbered-sections or PR-manifest heading — because a design directory
  also holds triage documents, ADR drafts, saved pre-mortem artifacts and requirements registers,
  and without the predicate the sweep either false-fails on all of them or becomes advisory prose.
- **`keel re-anchor <spec>`** (`src/keel/reanchor.py`, `docs/cli-reference.md`): the correction
  the gate already computes, applied instead of described. Defaults to the fold ledger, which sits
  inside the span `spec_hash` removes — so a repair cannot invalidate the certification it serves,
  and a test asserts the hash is unchanged across a default pass. `--body` also repoints prose
  anchors and says out loud that the hash has moved; `--check` writes nothing. Every refusal is
  reported by name: a repair that guesses would be worse than the manual `sed` it replaces,
  because the row would then pass the gate while pointing somewhere the fold never happened.
- **The changelog gate grows a version arm and a marker arm**
  (`scripts/changelog_currency.py`, `ci.yml`). The kit arm is unchanged. Version arm: a PR
  whose CHANGELOG gains a new newest heading must move the version strictly forward — the
  nine-site version lock then holds every site to that heading in the same CI run. Marker arm,
  advisory: a diff touching a contract-surface file (the gate ledger's schema, the CLI's
  exit-code surface) should carry the literal `(consumer-affecting)` marker on an added
  CHANGELOG line — the convention the header above now defines. Pure predicates, tested in
  `tests/test_release_flow.py`.
- **Tag discipline, as tests** (`tests/test_release_flow.py`, CONTRIBUTING). From v0.18.0 a
  release tag is annotated (`git tag -a` on the release's closing merge commit, so the tag can
  say when it was laid), and a tagged version's CHANGELOG entry set never changes after the
  tag exists — every SemVer tag, with the known historical edits exempted by name. The guard's
  first sweep over history found the same append-after-tag defect one release earlier:
  v0.16.0's section also gained an entry after its tag was laid (v0.10.0 and v0.12.0 carry
  older post-tag edits). Red-proved with a throwaway lightweight future tag before landing.
- **A stub claim has one home** (`keel.cli.STUB_COMMANDS`, `tests/test_claim_currency.py`).
  Wave 4 built `bind-check` and merged CI-green while README, one cli-reference paragraph and
  CONTRIBUTING's enforcement table still called it a stub — `changelog_currency.py`
  deliberately excludes those paths, so nothing fired. Now the docs that enumerate stubs are
  held to the CLI's own stub set in both directions, and README stops hand-enumerating the
  check set entirely in favour of the cli-reference table a test already pins.
- **A commit-msg lane** (`.githooks/commit-msg`, `.pre-commit-config.yaml`): Conventional
  Commit subjects (the types include `release`) and no AI-attribution trailers, enforced at
  commit time through the same tracked-hooksPath pattern as the pre-commit lane.

### Changed

- **An amendment is recomputed, not declared** (W7, `check_ready.py`). `spec_hash` answered the
  question "did the certified content change?" by removing a growing list of spans, one heading
  per incident. It stops growing here, and gains nothing: when the recorded hash disagrees with the
  current one, B2 recomputes with **every** declared `## Amendment` span removed and compares that.
  Agreement proves the certified content is intact and the difference is an addition the reviewer
  never saw — a different fact from "certified against an earlier revision", and a **derived** one.
  The design this replaces was a declared `Amends spec-hash:` field, which compares two literals
  the author types: it proves nothing and lowers the forgery cost to one copy-paste, where today's
  W5 at least compares a recorded literal against a recomputed digest. Every span, not the first,
  because the release discipline makes an amendment the sanctioned form for every
  post-certification change. **One state is excluded**: an operator-accepted CONDITIONAL-CERTIFY,
  where the Definition-of-Ready sheet already calls the mismatch the expected honest state of that
  close — without the exclusion the new letter would eat a signal the method deliberately keeps.
  `spec_hash` itself is unchanged, so the amendment's own text is still hashed and the block stays
  tamper-evident; the two hashes share one implementation, because the first cut reimplemented the
  removal, dropped the two spans the canonical hash has always removed, and could never have fired.
- **A fold-ledger anchor's identity is its snippet; the line is a coordinate** (W6,
  `check_ready.py`). Nine field reports across two rounds wrote the same throwaway re-anchoring
  script — three cycles over sixteen rows in one session, one of them producing a malformed row
  from a slipped `sed`; five cycles across two specs the next day; twenty-one rows after one
  section rewrite. When a ledger row's snippet is not on the line it cites but IS on exactly one
  other line, the fold is recorded against real, locatable content and only the coordinate is
  stale: that is now a warning naming the corrected line, not a failure. Scoped three ways, because
  each exclusion is a case where the repair would be a guess — a **weak** snippet (under twelve
  non-space characters) can match a coincidental line, a **range** anchor cannot be repaired at all
  (the snippet's original offset inside the window is unrecoverable, so the shift is
  underdetermined), and a snippet on no line or on several has nothing to resolve to. **A6 prose
  anchors are untouched**: they are the author's own citations rather than a machine-repairable
  ledger, and `_snippet_delta` returns a delta precisely on the unique-match case, so downgrading
  them too would have left the drift-delta cause key with no producer at all.
- **The report unit is about findings, not about violations** (`models.py`, `check_ready.py`).
  `Warning` gains the `cause` key `Violation` already carried, `count_causes` counts both kinds,
  and `Probe.causes` is computed over every finding of a check rather than over its violations
  alone. Without it, W6 moved the census's signature case — N ledger rows drifted by one uniform
  edit — onto a path where `causes` degenerated to `fired` and the grouped note disappeared
  entirely: the exact regression 0.15.0's report unit exists to prevent, reintroduced through the
  warning door, and silent, because the only uniform-drift fixture uses out-of-range rows that stay
  violations. Whether a finding blocks and how many defects it represents are independent
  questions. Caught by the round-2 re-gate of this wave's own spec, in code that had already
  shipped to a branch.
- **What a gate must observe** (`definition-of-done.md`). A blind post-execution audit of seven
  governed series — 68 findings, three BLOCKER, about thirty minutes, no execution — answered YES
  to "could a wrong PR have gone green?", and the causes were gate-**authoring** classes nothing
  constrained. Four items join the Definition of Done's field-derived group: a red companion is a
  committed artifact the gate executes, never a transcript or a commit-message narrative (four
  series accepted prose, one of them citing a mutation that had come back green); a change that
  adds to a counted set pins that set's inventory, because a deliverable that never arrives is
  indistinguishable from one that works (a pinned deliverable vanished with both its checks green,
  and five production bindings went missing without noise); a check never regenerates in place what
  it validates (four series' drift gates rewrote the corpus over the worktree, so any red
  self-heals on the second run); and every command the spec's Gate-commands section names maps to a
  check that runs or carries a named deferral (an independent oracle existed as a wrapper that
  skipped always, in two series, and was delivered with a syntax error inside a third). The
  Definition of Done is not a capped body; these join the two field-derived items already there,
  and the generic bind-your-commands stub is untouched. The series-file half of that audit —
  gate derivation, phase-scoping, review budget — is the orchestrator's layer and is routed out
  (ADR-0003).
- **An anchor that leaves the repository fails rather than expanding to an in-repo twin**
  (`check_ready.py`). Half of the backlog row's premise was already true — the filesystem resolves
  the parent segment, so `../sibling/path.py:12` verifies its snippet when the sibling is checked
  out beside this repo. The defect was the other branch: when the sibling is absent the basename
  search rglobs THIS repository and, on a unique hit, silently retargets the citation to an
  unrelated file of the same name, with a warning reading "the expansion is unique today". That is
  the vendored-twin trap 0.16.0 closed, reached through a different door. No new letter: the
  fixture corpus stages one tree and cannot stage a sibling, so the absent-sibling case earns an
  ordinary A6 mutant instead.
- **The kind-selected sheet gets a selector** (A14, `check_ready.py`, `pre-mortem-profiles.md`,
  `spec-template.md`). `pre-mortem-profiles.md` opened by saying its material was "dispatched only
  for the kind that needs it", and no selector existed: `Kind:` declares decomposition shape, not
  subject, and the two taxonomies had been collapsed onto one field name. The sheet was selected by
  the author remembering to read it. A `- **Profile:**` header field now declares the subject axis
  — `code` | `data-pipeline` | `measurement` — and **A14** validates it. Its own letter rather than
  a widening of A0, because A0's candidate count is the `Kind:` field alone: a Profile-only header
  would have fired a check with a zero denominator, and A0's existing mutant would have satisfied
  the new detector's positive-control obligation vacuously. Verify-when-present, and the scaffold
  ships the field RESOLVED to one token — a menu is read leading-token-first, so reordering one
  silently changes what every untouched scaffold declares.
- **The data-pipeline profile**, in that dispatched-on-demand home: population characterized over
  the discriminating field before the schema is assumed, a gate per named heterogeneity axis, a
  pilot constructed to contain one instance of each, an exact write-side reconciliation and a read
  check that DISCRIMINATES, every pinned clock pair evaluated against every read predicate, and
  every staged literal checked against the closed vocabulary that owns it. Seven field reports over
  two rounds, each a defect that reached production or a paid run past a green Part A and multiple
  blind rounds. *Displacement:* the header's two declarations now share one contract note and the
  standalone measurement note is gone — the notes are at 499 of their 500-word cap, one word under
  where this wave found them and one note fewer. **The fenced directive block is not touched**: it
  carries no selector line, and adding one there is the net-new directive prose KEEL-B09 gates.
- **The shipped bindings template's Orchestrator table gains its `This project` column.** It
  carried only the worked example while the sheet's closing line said "bind every row", so those
  four rows were slots no gate could read. An existing adopter's copied two-column table is
  unaffected: the header rule reads its last column correctly.
- **A fold-ledger row has one owner.** A6 and A11 scan the whole document, so they were
  re-checking the ledger's anchors under prose semantics — the same defect reported twice, by a
  check that cannot repair it, with a second fire in the hit-rate ledger. The ledger sub-table is
  masked out of their scan, offsets preserved.
- **The gate ledger's schema moves to v3** (consumer-affecting). An A12 failure class became a
  warning, so A12's and W6's `fired` counts are not comparable across that boundary; the
  ledger's own contract says a count must never be read across a version boundary silently.
- **The Definition-of-Ready sheet's budget is split in two, because it was two bodies sharing one
  number** (`tests/test_body_budgets.py`, `CONTRIBUTING.md`). A test makes a new check letter
  MANDATORY in the sheet's reference block, while the whole sheet was capped at the size it
  happened to be — so every check the gate gains cost prose budget forever, for a lookup table
  nobody reads end to end, and the two rules would eventually deadlock. The sheet's **prose** keeps
  a word cap (950, set at what it measures); the block is capped **per check entry** at its
  measured maximum (61 words) instead of in total. A re-aim, not a raise: the catalogue may grow,
  a line may not sprawl, and a second assertion holds that nothing but a catalogued check parses as
  an entry, so the per-line cap cannot be dodged by an unlettered line.

### Fixed

- **The release record around the v0.17.0 mistag.** The tag was not moved — a public tag that
  moves is worse than a mislaid one, because every clone that fetched it keeps the old object
  silently. Instead: the entries for work the tag never contained moved from [0.17.0] into this
  section, [0.17.0] below now describes exactly what `v0.17.0` ships and says so, and the
  version-site count's stray "eight"s (two docstrings, a CI comment) now defer to
  CONTRIBUTING's "Release discipline" section, the one home of that enumeration.
- **ADR-0019** folds the July agent-surface equivalence screen's verdict
  (no-gross-degradation, at screen strength) out of an unmerged branch tip into the record,
  and closes both stale eval branches.

## [0.17.0] - 2026-08-28

The delivery wave's opening: the kit's own text becomes something the CLI can show, and the
third doc-coverage gate closes. The wave's remaining machines — the ledger-identity repair, the
recomputed amendment, the bindings gate, the profile selector — ship in [0.18.0].

*Correction, recorded at the 0.18.0 cut: v0.17.0 was tagged at this release's section-cut
commit, and the wave's remaining PRs then merged while appending their entries here — so the
published tag did not contain most of what this section described. Those entries now live under
[0.18.0], the release that ships them; what remains below is exactly what `v0.17.0` contains.
The tag itself was not moved, and `tests/test_release_flow.py` now fails a released section
whose entries change after its tag exists (v0.18.0 onward).*

### Added

- **`keel show <name>`** (`src/keel/show.py`, `docs/cli-reference.md`): the kit's own bodies,
  printed from the serving bundle. `checks` is the Part-A reference block, `directive` is the
  fenced prompt dispatched on every pre-mortem pass, and any kit template comes back by stem.
  Three field asks in one corpus were requests for text that **already ships in the version the
  operator was running** — the round-≥2 re-gate posture, the one-verdict-per-artifact idiom, the
  module-form invocation recipe. None was an absence; each was a delivery that never arrived,
  because the method's text lives in files a session dispatches or scaffolds and never reads back,
  while a periodic post-hoc telemetry pass over the window's transcripts puts the CLI at 52 of 53
  keel invocations against one invocation of the skill that carries the method. `show` therefore
  adds **no text**: it reads the shipped file at run time, and a test asserts the projection is
  byte-identical to the sheet's block rather than restated in code, because a drifted copy of the
  directive would be worse than no command. `doctrine` is deliberately not a name — `docs/` is
  outside the built distribution, so serving it would mean copying it into the package, which is
  the duplication this command exists to avoid.
- **A coverage gate for `docs/templates-reference.md`** (`tests/test_templates_valid.py`): the
  third of three, and the one that was missing. A new command could not land undocumented and
  neither could a new plugin entry point, but a new kit template could — and `keel init` copies it
  into every adopting project. Same shape as the other two: glob the shipped set, never a
  hand-kept list.

## [0.16.0] - 2026-08-28

The conformance release: the owner's order becomes an artifact the gate can point at, and the
gate's own failure messages start naming the form they accept. Both come from the same reading of
the field round — the method's knowledge reaches a session through the CLI and the scaffold, and
anything that lives only in a template's prose or a doc page is, empirically, not delivered. A
periodic post-hoc telemetry pass over this window's session transcripts puts the CLI at 52 of 53
keel invocations, against one invocation of the skill that carries the method.

### Added

- **The requirements ledger, and DEVIATED as a state a session cannot grant itself** (A13,
  `src/keel/templates/requirements-register.md`, `check_ready.py`). A programme's opening
  instruction — the sources are read through the config layer — was replaced by hand-rolled
  readers as an unlabelled design decision. Three later specs certified Ready and four blind
  pre-mortems returned about seventy real findings; none could see the substitution, because each
  attacked the spec against the code and the data contracts and the ask existed nowhere a reviewer
  could open. The order was the one load-bearing input to this method with no durable artifact.
  Now: a register in the programme's repo holding the orders **verbatim** with stable `RR-<n>`
  ids; a `- **Requirements:**` header field naming it; a `## Requirements ledger` disposing every
  entry to a §N, `DEFERRED — <trigger>`, `OUT-OF-SCOPE`, or `DEVIATED`; and A13 failing a spec
  that leaves an entry unaccounted. A13 does not judge whether a disposition is RIGHT — that stays
  Part B (ADR-0002) — only that none is missing. **DEVIATED is the exception:** the other three
  are the author's call, and a departure from the owner's own order is not, so a DEVIATED row
  naming no ratification fails. Until the owner answers, the honest state is a spec that does not
  pass — which is the state that gets the question asked. Silent on a spec that declares no
  register: candidates 0, `n/a` in the hit-rate ledger, which is a different fact from a pass. The
  field ran this shape by hand on two specs before it was built and reported ~15 lines per spec,
  and that it was what let a post-compaction resume re-derive scope without relitigating it.
  Positive controls: an unaccounted order and a self-ratified deviation, one edit each, firing
  exactly A13.

### Changed

- **The failure path names the form the parser reads.** Three field classes, one cause: the gate
  said what was missing and never what it accepts, so the accepted form was learned by grepping a
  sibling spec. A2 now names the literal marker it searches (`acceptance criterion`) and the
  paragraph rule that makes a criterion split from its marker read as empty — a section that named
  the same idea in other words read as absent, with nothing in the message to say so. A8 names the
  cross-document escape it has honoured since 0.14.0 (a `.md` cue, a standards id); three reports
  rewrote the typographic convention out of their prose to satisfy the linter instead.
- **A unique basename match inside a vendored tree is refused, not expanded** (W3, A6/A11/A12).
  KEEL-B04 made expansion possible; in an estate that vendors its dependencies the copy is the
  likeliest unique match, so the WARN read "resolved, carry on" over the wrong file — an anchor
  that resolves to a file that exists and is wrong is worse than one that fails, because the
  warning closes the question. `dbt_packages` and `vendor` join the vendor set, and the violation
  names the twin and its directory class.
- **The invocation is a binding, and it resolves instead of pinning** (`method-bindings.md`). A
  consumer's bindings pinned `…/cache/keel/keel/0.15.0` against a cache holding 0.13.1 and 0.14.0:
  the prescribed command failed on a path that did not exist. The template never showed how to
  write that line, so every consumer improvised one, and the improvised form is the one that rots.
  Three forms that resolve — `${CLAUDE_PLUGIN_ROOT}` in-session, a newest-installed-copy
  resolution outside one, and the module form for a machine whose application-control policy
  blocks console-script executables. That last is also the second field report to hunt for a
  recipe shipped in `docs/installation.md` since 0.12.0, so it moves to the artifact the consumer
  keeps, with installation.md holding the reasons. Both forms were run from a neutral working
  directory before being written down.
- **The report-unit note stops giving anchor advice to a finding with no anchor.** Adding a check
  whose violations carry cause keys sent A12's instruction — "re-anchor the block; do not delete
  the rows" — to a reader whose defect is a requirements ledger. The note now names the count for
  every grouped check and keeps the re-anchor sentence for the checks that group by a moved
  anchor. Found by running the new gate end to end rather than by a test, which is the argument
  for running it.
- **The Part-A reference block gained a check and lost four restatements.** *Displacement*, as the
  promotion rule requires: A0's line is now the only home for what `Kind: single-change` relaxes —
  A1, A2, A4 and A5 each restated it — and W1's and W3's rationale clauses moved to the CHANGELOG
  entries that shipped them, A12 stopped repeating A11's bracket rule. The Definition-of-Ready
  sheet is 1,648 words against its 1,650 cap: one check richer, four duplications lighter, no cap
  raised.

## [0.15.0] - 2026-08-12

The gate-empiricism release: the spec gate stops being a catalogue of checks nobody had counted.
Every finding now names the check that raised it, a local ledger records opportunity as well as
fires, every check carries a positive control, and the reshaped gate is proved against the frozen
census cell for cell. The measurement bought to license the one remaining prose cut did not
license it, so no prose is cut here — the candidate bodies ship as measurement assets `keel init`
cannot reach. Design register: `docs/evidence.md` (the KEEL-B07 pre-registration and its dated
amendment, both written before any forward data).

### Added

- **Check ids on every finding** (T0.1, `models.py`): `Violation.check`, a `Warning(check,
  message)` type replacing the bare string in `GateResult`, and `models.CHECK_IDS` as the closed
  catalogue — A0–A12, R1, B1, B2, W1–W5, of which **W4** (B2's adoption nudge) and **W5** (B2's
  spec-hash mismatch) are new letters for warnings B2 already emitted and nobody could count.
  Identity is a field, never a `W1: ` message prefix: `where` is a coordinate and collides by
  design (`line N` from A3 and A8, `path:line` from A6, A11 and A12, `Pre-mortem certification`
  from four B1 conditions), so any count keyed on it fuses distinct checks. Nothing downstream is
  countable without this, which is why it came first.
- **The gate hit-rate ledger, in three states** (KEEL-B07, `src/keel/gate_ledger.py`,
  `keel gate-health`, `docs/cli-reference.md`): each check reports a `Probe(check, candidates,
  fired, causes)` — `candidates == 0` is *n/a*, `candidates > 0` with no fires is *clean*, and
  only the second is evidence. A two-state count cannot distinguish *inert* from *never had an
  opportunity*, which is the distinction eleven verify-when-present or conditionally-relaxed
  checks turn on. Privacy is a type boundary rather than a habit: the writer only ever sees a
  `LedgerLine` whose every field is an int, bool, closed enum, hex digest or slug, so a free-text
  field is unrepresentable and `Violation.message` cannot reach it by any path; the spec is a
  digest, never a stem, because stems name a project's roadmap. Local only, nothing uploaded,
  `KEEL_GATE_LEDGER=off` disables it, and writing is fail-open — the 0/1/2 exit codes are
  unchanged and pinned. `keel gate-health` reads it back per check, split by author-loop
  (`--structure-only`) and full-gate runs.
- **A positive control for every check** (T0.2, `tests/fixtures/adversarial/`): one realistic spec
  over a staged mini-repo that fires **nothing** — the false-positive floor — plus one minimal
  edit per check that must make exactly that check fire. The assertion is set equality, never
  membership: a mutant that trips three checks is a bad fixture, not a strong one. The corpus is
  not a keel document and names no keel concept, because an oracle sharing vocabulary with the
  artifact under study cannot report on it. A check that has never fired in the field is either
  sharp and internalised or broken, and from outside those are the same observation; this is what
  tells them apart, for the price of a pytest run rather than a paid trial. A coverage assertion
  requires a control per catalogued check (A3 the recorded exception — its power is already proven
  in the field).
- **`pre-mortem-profiles.md`** — the kind-selected sheet (partial KEEL-B10): material dispatched
  only for the spec kind that needs it, opening with the measurement/experiment design sheet and
  the seven Part-B reviewer items that gate it. A code spec never pays for it. Partial on purpose:
  the DoR sheet's copies moved here and were deleted, but the pre-mortem prompt's own
  eval/experiment lenses are not folded yet — that is a directive-body edit, and it waits behind
  KEEL-B09. Until it lands, those three probes have two homes, which `docs/backlog.md` records.
- **Candidate core bodies** (`src/keel/templates/core/`, `tests/test_core_variants.py`): the
  ablation arms for "is the kit's prose necessary?", built by **deletion only** — every line of a
  core body appears, in order, in the body it was cut from, so the diff is the independent
  variable and cannot quietly become a rewrite that measures wording. They are **candidates, not
  templates**: `keel init` globs the kit directory non-recursively and cannot reach the
  subdirectory, and a test pins that, because a later refactor to a recursive glob would ship two
  competing spec templates to every adopting project.
- **The pre-registration for the ledger** (`docs/evidence.md`): what each count is expected to
  show, and the dispositions the ledger fires by itself, fixed before any data arrived. Two
  demotions argued for during the instrument's design are explicitly **not** taken — A7 has 33–34
  material units across 18 specs and A9 has 12 across 7, against a standing bar of ≥40 across ≥15
  revisions in ≥3 repos.

### Changed

- **The kit stamp survives authoring, and W1 widens to the case that occurs** (T0.3): the stamp
  moves from an HTML comment below the closing rule to the visible header (`- **Kit:** X.Y.Z`)
  beside Date and Status, because a hand-copied spec dropped the comment silently — no authored
  spec in the census carried one, so W1 had zero material forever. W1 now also warns on an
  **unstamped** spec. The legacy comment form is still read: retiring it from the template does
  not retire it from the specs already carrying it. The version-consistency test follows the stamp
  to its new home.
- **`Kind:` ships resolved, not as a menu** (T0.3): the scaffold shipped `series | single-change`
  while the parser reads the leading token, so an untouched scaffold silently declared whichever
  kind was written first — reorder the menu and every untouched scaffold silently relaxes A1/A4/A5.
  The template now declares one resolved kind (`series`, which relaxes nothing) and names the
  alternative in prose; doctrine §3 carries the adoption-time rationale.
- **W2 stops invalidating the certification it warns about** (T0.4, KEEL-B25/W8): the header
  `Status:` line leaves the hashed span, exactly as the certification section already had — the
  exclusion is the header *field*, not the word, so a `Status:` line inside a numbered section is
  content and still binds. Obeying W2's advice used to move `spec_hash` and invalidate the
  `Spec-hash:` in the artifact the same run had just verified. **Migration:** every `Spec-hash:`
  already recorded in a saved pre-mortem artifact is invalidated, surfacing as a one-time wave of
  W5 "certified against an earlier revision" warnings — the expected state, not a defect, cleared
  by re-running `keel spec-hash`. The hash's scope is now documented as pinned per gate MINOR, the
  contract W1's kit-skew semantics already carried (`docs/cli-reference.md`).
- **A10's three reproduced defeats are closed** (T1.3): the invariant-key window becomes the
  claim's own paragraph (it was prev/this/next line, so a claim three lines below its subject was
  invisible), and the negation lookback stops at the nearest sentence or clause boundary (it ran
  back four words across them, so an ordinary aside — "is, once again, enforced" — read as a
  deferral). Real deferrals put their negation next to the claim and still suppress. The widening
  is fenced three ways, per the 0.11.0/0.13.0 lesson: the corpus's clean spec must stay silent,
  every mutant must still fire exactly its own check, and A10 runs over this repo's own shipped
  prose — which is where window logic tuned on synthetic fixtures goes wrong.
- **A fold-ledger confirmation may name a range** (T1.4): `artifact:lo-hi` in an A12 cell, so a
  reviewer confirming a fix that spans lines no longer has to drop the range or record a line the
  fix does not live on. A `.py`/`.pyi` range must close every bracket it opens, as A11 already
  requires, and a snippet is matched against the range rather than one line. *Displacement:* the
  two spec-template notes this widened were compressed in the same edit, not waived — the
  gate-adversarial-examples note and the fold-ledger note, so the 500-word contract-note cap held.
- **The report unit: one edit is one cause** (T1.2): a `Violation` carries a `cause` key and
  violations sharing it are one defect. One insertion above a self-anchored fold ledger produced
  **57 A12 violations** at a uniform shift; counting those as 57 findings made A12 look like the
  noisiest check in the surface and left "how many things are actually wrong here?" unanswerable.
  Anchors failing against the same target group; where a snippet lets the shift be computed, only
  anchors sharing the delta group. A violation with no key is its own cause, so nothing is silently
  merged — the grouping deliberately **under**-groups, because over-reporting is honest and
  over-grouping hides. The CLI lists every violation and adds one line naming the cause count, with
  the instruction the field asked for: re-anchor the block, do not delete the rows. `fired` still
  counts every violation; the ledger schema moves to **v2** and marks the boundary — `fired` is
  comparable across it, `causes` is not.
- **One home per fact, and the ratchets that keep it** (T0.5): eight relocations down the frequency
  gradient plus two deletions of verbatim second homes. A clause costs its words every time the
  body carrying it is dispatched, so the default disposition for prose is relocation, not deletion —
  and a relocation is information-preserving and owes no measurement. Out of the spec-template: the
  `Kind:`/`Phases:` rationale → doctrine §3; the ADR "next free number on your base" trap →
  `adr-template.md`; release-notes-in-wave → `definition-of-done.md` (it is a *done* condition); the
  experiment-design section → `pre-mortem-profiles.md`. Out of the DoR sheet: the hand-written
  Part-A checklist and the seven eval/experiment Part-B items. Contract notes **918 → 499 words**,
  the DoR sheet **2,242 → 1,619**. *Ratchets:* the contract-note cap goes **925 → 500** and the DoR
  sheet gets its first cap, at the measured **1,650** rather than the 1,300 the reshape aimed at —
  the remaining candidates are held behind a measurement that has not run, and a cap chosen to
  force an unlicensed cut would be a verdict dressed as a budget (`CONTRIBUTING.md`,
  `tests/test_body_budgets.py`).
- **The two consumed checklists foreground what they add** (T0.6, partial KEEL-B33): both files now
  have external consumers by reference, so **nothing is removed** — what changes is order and one
  framing sentence each. `definition-of-done.md` leads with the two field-derived traps (a wrapped
  tool must have RUN TO COMPLETION; every referenced artifact is `git ls-files`-tracked), neither
  inferable from a project's own toolchain, and marks the generic block as the bind-your-commands
  stub it is. `review-checklist.md` moves Gate completion to the top and states that ordinary code
  review is **delegated** to the reviewer and the linters — without that sentence a later collapse
  of the generic items reads as amputation. The ordering effect itself is unprovable here and is
  taken as a judgement with a bounded downside: zero words removed, reversal is one revert.
- **A non-change, recorded** (T0.7): a pre-mortem ablation measured *danger framing* inert in
  agent-directed prose. The kit's only agent-directed blast-radius text is not danger framing — it
  names what else the fix reaches, which is target naming, the highest-value measured property in
  that same body — and doctrine's blast-radius language routes a human decision the study never
  scoped. A measured null is scoped to what was measured; `tests/test_consumed_lines.py` pins the
  field's target-naming form so the register cannot drift later into the thing the null was about
  (`CONTRIBUTING.md`, gate-health 3a).
- **Docs against the code**: `docs/cli-reference.md` gains `keel gate-health`, the ledger section
  and the corrected `spec-hash` scope; `docs/glossary.md` carries the current check catalogue
  (A0–A12, R1, B1, B2, W1–W5), the finding-identity rule and the stamp's new home;
  `docs/doctrine.md` §3 carries the `Kind:`/`Phases:` rationale; `CONTRIBUTING.md` records the
  positive-control obligation (1a), the ledger as machine-recorded with the three-part standing bar
  for a cut, and the scoped-null rule (3a). The release-cut sweep corrected four claims this wave
  invalidated: the release now bumps **nine** version sites (the candidate core's stamp is coupled
  to the template's by the strict-subset test, and a missed bump reds the suite), **four** capped
  bodies rather than three, Part A is `A0–A12, R1` in `README.md` and `docs/glossary.md`, and the
  kit is eleven templates behind seven CLI commands in `docs/backlog.md`'s fold row.

### Removed

- **Two verbatim second homes in the spec-template** (T0.5): "Out-of-wave consumers", which declares
  itself ungated and whose home is the pre-mortem directive body, and "Counting", a verbatim copy of
  that body's own line.
- **The DoR sheet's hand-written Part-A checklist** (T0.5), which restated the fenced reference
  block in looser words. The deletion is proved rather than asserted:
  `tests/test_templates_valid.py` maps every deleted line to the check that carries it and asserts
  the surviving block still names every letter in the catalogue.

### Measured

Stated in the three-way vocabulary — proven / not-proven / not-measurable — because a gate that
holds consumer specs to "every cited referent resolves" owes its own claims the same bar.

- **A $0 retrospective census**, run before anything was built: **19 specs against three trees**,
  with a **44-document control arm** of design documents in these repos that were never authored to
  the method. It is what turned "which checks matter" from an opinion into a base rate.
- **Zero regression, proved rather than asserted**: the reshaped gate re-run against the frozen
  census — **1,083 (spec, tree, check) cells compared, 0 mismatches**, all 19 specs byte-stable
  since the census. Intended movement only: W1 material **0 → 19 specs** (0 → 57 warnings, and
  0 → 44 documents in the control arm), A10 **0 → 3 cells** on 1 spec.
- **Every widening was re-run against the control arm before being called a fix** — the standard
  the pre-registration already set for A8, applied to this wave's three (A10's paragraph window,
  W1's unstamped case, A12's ranges). Over the 44 documents the fired set is **identical, document
  for document, on all 19 checks**; the only movement is W1's intended 0 → 44.
- **The kit-core ablation is bought at stage 1 only**: **24 of 48 planned trials, $9.7572**, every
  trial completed and valid. The saturation gate passed — the deciding note-only class *was*
  exercised, so the "no arm ever fails, so no power" branch of the pre-registered cut rule does not
  fire — and **stage 2 is unbought**. So "the kit's core is sufficient" is **not measured**, not
  null: only five discordant pairs were realised, which caps the attainable evidence at p = 0.0625
  before any pair is looked at, and the observed 4:1 discordance runs *toward* the full body
  (10/18 vs 13/18 overall). One pre-registered signal runs the other way on `behaviour/unstated`
  (10/12 core vs 7/12 full, discordance 0:3) — two underpowered signals in opposite directions,
  which describes an instrument without power rather than a tie to break by preference. No
  non-inferiority margin was ever registered, so "matches" has no numeric meaning to fall back on;
  choosing one now would mean choosing it against the data. **Nothing is cut on it.**
- **What stays unmeasured**, recorded rather than papered over: **12 of 19 checks never fired under
  either gate**, so a regression in them is undetectable in this corpus — A8 the sharpest instance
  at 1,230 `§N` references across 19 specs with zero fires. A10's and A12's false-positive rates
  have **no material** in the control arm (no control document carries an Enforcement-status table
  or a fold ledger) and are recorded as *unmeasured*, not zero. A5's and R1's SHARP status each
  rests on one weak hit — A5's has a robust core of 0, R1's is dated three days *before* R1 shipped
  — so a zero-fire forward record for either is consistent with that base and is **not** a
  regression. And whether a check is worth its author-side cost remains the comparative claim
  ADR-0015 retired; this instrument counts opportunity and fires, and does not reopen it.

### Origin

- The gate audit and the $0 retrospective census over the existing spec corpus (maintainer-local —
  see `docs/evidence.md`), plus KEEL-B07 from the 2026-08-11 improvement backlog. Built on
  `feat/gate-empiricism` (PR #18); the companion eval report lives with the harness that ran it
  (`grimaldost/fathom`, `eval/keel-gate`). Regression tests **214 → 317**; every behaviour-changing
  section ships at least one, and every check ships a positive control.
- The cross-vendor enrichment panel (standing non-blocking practice since 0.9.0) **did not run** for
  this release — a recorded decision, not an omission. The adversarial read it substitutes for was
  an in-arc critique pass over the evidence write-up, which confirmed fifteen defects; three claims
  moved as a result, two of them by splitting into a proven half and an unmeasured half.

## [0.14.0] - 2026-08-11

The backlog-wave-1 release: nine items from the 2026-08-11 improvement backlog
(`docs/backlog.md`), driven by the feedback-triage and feature-review pass. One structural
change (the pre-mortem directives folded to a single home, ADR-0017), three gate wideners
(spec kinds, the shared field parser, reviewer-form anchors), and the release loop itself
machine-enforced. Design register: ADR-0017.

### Added

- **A declared spec kind sizes the Part-A structural trio** (KEEL-B01, `check_ready.py`):
  `Kind: series | single-change`. A `single-change` spec may omit the trio sections
  (absence-ok, presence still fully checked) with the ≥5-word acceptance floor moved to
  document scope as the compensating control; an unknown kind fails naming the token, and
  each relaxed absence names the exact heading plus the relaxing declaration.
- **Reviewer-form anchor resolution** (KEEL-B04, `check_ready.py`): A12 accepts the anchor
  form keel's own pre-mortem reviewer emits, resolving a unique basename with a WARN (W3)
  that names the expansion; line range and snippet are still verified against the resolved
  file, and ambiguity fails naming the candidates.
- **Body budgets** (KEEL-B06, `CONTRIBUTING.md`, `tests/test_body_budgets.py`): explicit
  word caps for the three bodies that only grow, with a test asserting the doc and the
  suite carry the same numbers.
- **The release loop, machine-enforced** (KEEL-B08, `scripts/changelog_currency.py`,
  `tests/test_release_flow.py`, CI `changelog-currency` job): a PR that touches a
  shipped-kit path with `CHANGELOG.md` unchanged fails, and every released version carries
  its `vX.Y.Z` tag (0.11.1–0.13.1 tagged retroactively).
- **The pre-commit hook, installed in the form this environment runs** (KEEL-B05,
  `.githooks/pre-commit`): `core.hooksPath` invoking `uv run python -m pre_commit`,
  covering ruff, ruff-format and `ty check src`; pytest stays CI's, and CONTRIBUTING now
  carries an enforcement-status table stating which gates run where.

### Changed

- **One home for the pre-mortem directives** (KEEL-B02, ADR-0017):
  `src/keel/templates/pre-mortem-prompt.md` is the single source;
  `agents/pre-mortem-review.md` is a thin identity + dispatch + output-contract wrapper
  that reads the template at run start (named fallback, announced when unreachable). Total
  pre-mortem surface 4,768 → 3,111 words; the 34-marker drift guard is replaced by tests
  that pin the arrangement.
- **One field parser for Part A** (KEEL-B03, `check_ready.py`): `_first_path_token` is the
  single home for path-valued fields (a `Certification artifact:` cell no longer eats
  trailing prose); A12 names the cell it read; the column-break diagnostic runs ahead of
  the anchor search; A8 skips a References section.

### Removed

- **The empty hooks placeholder** (KEEL-B29, `hooks/hooks.json`): deleted by inspection —
  the declaration was empty and the manifest test now asserts the inverse invariant (a
  `hooks.json` that exists must declare a real hook).

## [0.13.1] - 2026-07-15

Capacity-dispatch vocabulary: the Route & Budget map names the role that owns task→model
routing, and the series skeleton's tiers are labelled in keel's own vocabulary so a reader
cannot read them as another tool's tier words. Docs and templates only — no gate, CLI, or
schema change.

### Added

- **The capacity-dispatch role in the Route & Budget map** (`docs/doctrine.md`,
  `docs/method-bindings.md`, `src/keel/templates/method-bindings.md`): the map now names the
  role that owns task→(model, effort) routing, so a series author binds it explicitly instead
  of leaving the slot implicit. Guarded by `tests/test_doctrine_bindings_currency.py`.

### Changed

- **The series skeleton labels its tiers as model-family names**
  (`src/keel/templates/series-toml-skeleton.md`, `docs/templates-reference.md`): the
  skeleton's tier pins were already family names (`haiku` / `sonnet`) — keel's own
  vocabulary, not another tool's `weak`/`mid`/`strong` — and the label now says so, so a
  reader porting a series between tools does not translate the wrong way. Guarded by
  `tests/test_templates_valid.py`.

## [0.13.0] - 2026-07-10

The field-hardening release: five recurring field gaps moved to their enforcing layer (ADR-0016),
and the headline comparative claim retired at ADR-0013's run-or-retire deadline (ADR-0015). Design
registers: ADR-0015, ADR-0016.

### Added

- **The shared text-segmentation layer** (`check_ready.py`, §1): `_mask_inline_spans` (a prose view
  that space-fills inline-code spans, wrapped-across-a-line-break included) and `_split_cells` (a
  backtick- and `\|`-aware table-row splitter) replace five divergent per-check masking idioms. A3's
  angle idiom and A8's `§N` detection read the prose view; both table parsers read `_split_cells`.
- **A CHANGELOG heading-chain test** (`tests/test_plugin_manifest.py`, §2): shape (no
  `## [Unreleased]`; releases cut directly), strict descending SemVer by parsed integer tuple, and —
  the layer that bites the 0.12.0 F1 defect — no `### kind` repeating inside one release section.
- **The operator close** (`definition-of-ready.md` Part B, §4): the sanctioned discharge of an
  operator-accepted CONDITIONAL-CERTIFY — the verdict stays CONDITIONAL-CERTIFY + named Operator + a
  discharge note; the B1 WARN and (when a discharge edits the spec body) B2's earlier-revision WARN
  are the expected honest state, never silenced by recomputing the hash; a confirm re-gate is
  optional per the round economy. B2's hash-mismatch WARN gains an operator-close pointer on that path.
- **A `consumed_input` findings-schema field** (prompt ⊕ agent, drift markers 33 → 34, §6): a
  predicted cross-artifact coupling names the concrete input the dependent consumes, or downgrades to
  a hypothesis with a disconfirming test rather than an asserted MUST.
- **A VCS-tracking Definition-of-Done line** (§7): every ADR/spec-referenced durable artifact is
  `git ls-files`-tracked, so a stray ignore rule cannot drop a referenced file from the merge.

### Changed

- **Part-A behaviour flips at syntax edges the fence doctrine could not reach** (§1): an angle
  placeholder inside a line-wrapped inline-code span no longer false-fires A3; a backticked `§N`
  glyph mention no longer fires A8; a slash- or en-dash-joined section range keeps its doc cue (A8) —
  with a named lenient direction (an intra-spec dangler immediately after a comma/dash-joined
  cross-doc run reads as part of the range); a fold-ledger, manifest, or concept cell carrying a
  backticked pipe parses correctly (A12/A4/A5); a genuinely bare pipe in a ledger cell now names the
  column break. A backticked legacy token (`` `TODO` ``) still fires, per the fence-only doctrine.
- **The A6 anchor-snippet mismatch message states its parse** (§3) — it read the backticked token
  after the anchor as a snippet; a guard test keeps the spec-template free of gate-parseable anchors.
- **`reflection-triage.md` lands and sweeps** (§5): a sweep-the-sink first step (open rows of every
  prior triage doc are input) and a two-branch "land" terminal step (apply in-context, or hand off to
  the method's feedback intake), with a row-closure rule and the CHANGELOG-owner disambiguation.
- **`apply-method` reads the project's bindings first** (§8); `keel init` runs only when the kit is
  absent.
- **The spec-template states the anchor authoring contract** (§9): repo-root-relative form, the
  adjacency rule, the claim-anchor snippet rider, and the A5 body-claim requirement — pinned by needles.
- **Release-flow guards** (§10): CONTRIBUTING + AGENTS record that gates run unpiped and that the
  release pre-mortem states whether the cross-vendor panel ran; CI gains `uv lock --check` for the
  eighth version site (`uv.lock`). The version-consistency test reads seven text sites; the release
  bumps eight (uv.lock via `uv lock`).
- **The comparative claim is retired, unmeasured** (ADR-0015, §12): doctrine §1, `docs/evidence.md`,
  and `docs/concepts.md` drop the "pending" qualifier; README's wager line points at `docs/evidence.md`;
  the fathom instrument evidence is cited by its public repository; the priced reopening path is
  recorded (maintainer-local, no date). `tests/test_claim_currency.py` pins it.

### Origin

- The 2026-07-09 post-0.12.0 field triage (maintainer-local — see `docs/evidence.md`) → ADR-0015/0016
  → the 0.13.0 spec (`docs/design/2026-07-10-keel-0.13.0-spec.md`, maintainer-local), gated by a
  two-round blind pre-mortem arc (1 BLOCKER + 2 MAJOR + 6 MINOR folded, then an operator close).
  Regression tests per behaviour-changing section (162 → 184).

## [0.12.0] - 2026-07-06

The certification-artifact release: closes ADR-0013's deferred design calls (B2, the read-only
reviewer's honesty contract, the A4 subset convention) and formalizes the round economy the
0.11.0 field wave kept hand-rolling. Design register: ADR-0014. Spec gate arc: three blind
pre-mortem rounds, 22 findings folded (1 BLOCKER — the certification hash as first designed was
unstable under fold-ledger growth — caught before any code).

### Added

- **B2 — artifact-backed certification** (`check-ready`): a certification may name its saved
  pre-mortem output (`Certification artifact:`); B2 then verifies the file exists, its last
  line-anchored `PREMORTEM-VERDICT` token agrees with the recorded Verdict (leading-token parse —
  an identity suffix is inert), and its `Spec-hash:` matches the current spec (mismatch = WARN
  "certified against an earlier revision"; no artifact named = adoption WARN). New
  `keel spec-hash` prints the canonical hash — sha256 of the spec with its certification
  section's lines **removed** (not blanked), so the hash is invariant to certification-block
  growth and CRLF/LF. Warnings now print on **both** CLI exit paths (a failing spec no longer
  hides its WARNs). `keel-premortem.md` carries the save-the-artifact protocol; honest framing
  everywhere: B2 raises forgery cost, it does not prove blindness (ADR-0002/ADR-0014).
- **The pre-mortem output contract v2** (prompt ⊕ agent, byte-identical; MARKERS 28 → 33): a
  re-gate posture for round ≥2 (audit each prior finding RESOLVED / PARTIALLY-RESOLVED /
  UNRESOLVED before hunting new ones); an optional `cleared:` list (verified-correct claims
  recorded as confirmations); a structured `conditions:` list on CONDITIONAL-CERTIFY;
  `blast_radius:` in the finding YAML when a fix touches shared/global config;
  `unverified-offline` generalized to every execution-requiring directive with an
  `Unverified-offline:` count; reviewer identity stated after the verdict token (the bundled
  agent's identity line is a version-consistency site, so a stale plugin cache self-announces);
  and the caller-records clarification — the agent stops reporting its read-only-ness as a
  deviation.
- **The round economy** (doctrine + `keel-premortem.md`, ADR-0014): two rounds when round 1 found
  a BLOCKER, the spec touches an irreversible/shared-contract surface, or the set is
  fresh-drafted from an adjudicated catalog; one pass with executor-verified folds for LOW-stakes
  reversible rounds; one targeted confirmatory pass after an upstream merge. The final pass
  always re-reads the folded spec.
- **SERIES-pass decomposition completeness** (prompt ⊕ agent): every headline property and
  referenced asset is BUILT by a named PR, and each acceptance test is ABLE to prove its
  invariant (stub vs real-process).
- **Generated-artifact freshness, both directions** (prompt ⊕ agent + spec-template): touching a
  source surface enumerates its downstream generated/mirrored/golden artifacts even when no PR
  plans regeneration; the template's DoD carries the declaration line the pre-mortem challenges.
- **Reflection-triage grounds its promotions**: a new procedure step verifies the mechanism a
  candidate promotion names against current source before it is written; emitted triage docs
  open with a `# Triage —` H1.
- **The Phases header convention** (A4, ADR-0014): `- **Phases:** Decide+Specify (Decompose:
  skipped)` relaxes the manifest requirement to absent-ok for a declared non-series round — a
  present manifest is still fully checked; nothing else relaxes.
- `docs/method-bindings.md` (keel's own filled sheet — the real worked example),
  `docs/getting-started.md` (the first full loop, exact commands), `docs/glossary.md`.
- `ADR-0014`: the certification artifact and the round economy (resolves ADR-0013 items 1–3).

### Changed

- `check-ready` fold-ledger rows may carry a verified snippet (`` `path:line` `snippet` `` — A12
  matches it against the anchored line, so in-range drift no longer decays silently), and
  non-resolving anchors with a unique repo basename get a "did you mean `<relpath>:<line>`?" hint
  (vendor/VCS trees excluded); A5 "to be created" paths are claimable by a unique basename named
  in a section body.
- `spec-template.md` ends with a kit stamp (`<!-- keel kit X.Y.Z -->`); `check-ready` WARNs on a
  kit↔gate MAJOR.MINOR mismatch — including under `--structure-only` — and stays silent on absent
  stamps; `check-ready` also WARNs when a certification is recorded while the header Status still
  says draft. `skills/apply-method/SKILL.md` states the keel version it ships with. The
  version-consistency test now reads **seven** sites.
- `CONTRIBUTING.md`: a post-certification change to an open release lands as a spec amendment
  section (panel ARCH-8); window/neighbourhood check logic is tested against the shipped
  template's own artifacts (gate-health).

### Origin

- The 2026-07-06 post-0.11.0 field triage (8 reports: two six-spec two-round gate arcs, two
  consumer waves, a greenfield build, a controlled single-round data point; maintainer-local —
  see `docs/evidence.md`) + ADR-0013's scheduled 0.12.0 items. Spec:
  `docs/design/2026-07-06-keel-0.12.0-spec.md` (maintainer-local), gated by a three-round blind
  pre-mortem arc — 22 findings folded, including a BLOCKER in the certification-hash design
  caught before any code. 38 new regression tests (124 → 162); every gate-behavior section ships
  at least one.

## [0.11.1] - 2026-07-06

Docs-only patch (the panel-tail triage's docs lane; no gate-behavior change). Sub-threshold round
per doctrine §6 — the 0.6.1 precedent.

### Changed

- Pre-ADR-0002 "signed" wording retired everywhere it survived: the DoR's Part B is "certified by a
  non-author reviewer" (`skills/apply-method/SKILL.md`, `docs/templates-reference.md`,
  `spec-template.md`).
- Private working vocabulary removed from public docs: SP2/SP3 are now "the template kit" and "the
  upgrade set" (`docs/doctrine.md` §7, `src/keel/templates/README.md`); "the FIRE step" is "the
  orchestrator's file-staging step" in `pre-mortem-prompt.md` ⊕ `agents/pre-mortem-review.md`
  (byte-identical, drift-guard markers intact); DC4-B, used by the prompt/agent, is now defined in
  doctrine sharpening 5 (standing cross-artifact consistency) — and the stale "three axes" cardinal
  was dropped rather than re-counted.
- The 30× cost-of-defect note is qualified as what it is: one program's observational retro, two
  design-time catches, no counterfactual arm, maintainer-local corpus (`docs/doctrine.md`,
  cross-referencing `docs/evidence.md`).
- `series-toml-skeleton.md` no longer points at another tool's unreachable doc; it states the
  minimal `[[pr]]` contract the method reads (`id`/`prompt`/`section`/`tier` + `[budget]`).
- `docs/installation.md` + `docs/cli-reference.md` document the `python -m keel` module entry point
  (shipped since 0.4.0) as the fallback where an application-control policy blocks console-script
  executables — field-hit on a real consumer wave.
- `spec-template.md` names the gate-adversarial-example rule: quote gate-scanned tokens (a literal
  `Verdict:` line, a bare to-do marker) only inside code fences, which the gate masks.

### Origin

- The 2026-07-02 panel-tail triage's docs-PR lane (T1a–T1g) + two post-0.11.0 field findings
  (`2026-07-03-mantis-agent-researcher-pivot`, `2026-07-02-keel-0.11.0-self-build`;
  maintainer-local corpus — see `docs/evidence.md`).

## [0.11.0] - 2026-07-01

The enforcement-gap release. A six-lens blind skeptic panel (Fable 5, max effort; two lenses ran the
CLI against adversarial specs) found the DoR gate enforced less than it documented and false-failed
ordinary prose, and that the plugin adoption chain broke for a non-author machine. This closes the
mechanizable half; the design calls are recorded and deferred (ADR-0013).

### Fixed

- **`check-ready` is now fence-aware** (`_mask_fenced`): fenced code is masked before section-splitting
  and every line scan, so a fenced example `Verdict: CERTIFIED` can no longer shadow a real recorded
  REJECTED verdict (a reproduced B1 forgery), and a quoted `# TODO` / `### heading` no longer
  false-fails an honest spec.
- **A4 is a real bijection**: the section id is read only from the "Implements section" column — one
  section per PR row, one PR per section — so one PR citing two sections fails and a `§N` in a comment
  cell no longer miscounts.
- **R1/A12**: a fold-ledger row with fewer than three cells is a violation, not a silent skip.
- **A6 anchors**: a backticked `host:port`, URL, or `path:line:col` no longer false-parses as an anchor;
  the optional snippet is same-line and not itself anchor-shaped (so two adjacent anchors are both
  checked); a known extension-less file (`Makefile`) resolves; a backslash or absolute path is rejected
  as non-portable; a directory anchor no longer crashes (`is_file()`).
- **A2 / A3**: the acceptance criterion is counted only within its own paragraph (an empty criterion
  followed by prose no longer passes), and a leftover `<...>` template placeholder outside code fails —
  so a minimally-edited `new-spec` stamp no longer passes the whole gate.
- **A10**: scans across a hard line-wrap, keeps a backticked invariant key, and uses real negation cues
  (`n't` / `yet` / `to be`) — fixing both the wrap/backtick bypass and the common-word false-fire.
- **A9 / A11 / A8 / B1**: A9 requires a column-0 (importable) symbol; A11 also fires on a tail-truncated
  range; A8 treats `ADR-`/`RFC-`/`PEP-` section references as cross-document; B1 rejects a second
  (appended, retracted) Verdict line.
- **Exit codes**: a directory or non-UTF-8 spec is not-runnable (exit 2) via a `format_error`, not a raw
  traceback at exit 1.
- **Plugin adoption**: commands and the `apply-method` skill address plugin files as
  `${CLAUDE_PLUGIN_ROOT}/…` and run the CLI from the bundle (`uvx --from ${CLAUDE_PLUGIN_ROOT} keel …`);
  the skill binds the copied `method-bindings.md`, not the packaged master; `keel-premortem.md` carries
  the full certification-record protocol so it composes with `check-ready`; `installation.md` fixes the
  invalid `uv add --git` and documents `uv tool install` + tag pinning.
- **Drift guard**: a live prompt↔agent divergence is fixed (the agent's DC1 bullet had dropped "and
  sibling repos"), and a verbatim clause-identity check is added; the guard's guarantee is stated
  honestly (marker-presence + clause-identity, not "can never drift").

### Added

- `docs/evidence.md` and ADR-0012 (the publication boundary): public docs no longer cite gitignored
  evidence as if it resolved; the maintainer-local corpus is labelled unpublished.
- `ADR-0011` (the enforcement gap) and `ADR-0013` (deferred design calls: B2 artifact-backed
  certification and the agent-tool decision → 0.12.0; the A4 subset-of-phases relaxation → 0.12.0 or a
  real external report; the validation experiment → 0.13.0 run-or-retire).
- Self-application guards: a version-consistency test across the four sites + the newest CHANGELOG
  heading; a CLI-reference-coverage test; `_resolve_base`'s first nested-spec test; a CI matrix
  (ubuntu + windows) using `uv sync --group dev`.

### Changed

- `CONTRIBUTING.md` and `docs/doctrine.md` separate machine-enforced gate-health rules from unshipped
  maintainer disciplines (gate hit-rate tracking, fail-closed triage) — the over-claim class keel's own
  A10 gate polices in specs.
- `docs/cli-reference.md` gains `new-spec`, `--structure-only`, and `--version` (four releases stale).

### Origin

- The 2026-07-01 six-lens blind skeptic panel (`docs/feedback/2026-07-01-skeptic-panel-fable5.md`, 76
  findings across architecture / gate red-team / cold-user / epistemology / code / integration lenses;
  maintainer-local). Spec: `docs/design/2026-07-01-keel-0.11.0-spec.md`. 28 new regression tests (25 in
  `tests/test_check_ready_enforcement_gap.py` + 3 cross-artifact guards; 124 total); each of the ten
  spec sections ships at least one. Not every finding shipped — the deep design
  calls are deferred with triggers in ADR-0013, not silently dropped.

## [0.10.0] - 2026-06-28

### Added

- **The measured-unit causal-path & capability audit** — a pre-mortem directive carried in BOTH
  `pre-mortem-prompt.md` and the bundled `pre-mortem-review` agent (pinned by the `inert-treatment`,
  `side channel`, and `enforcement mechanism` drift markers) plus matching eval-spec DoR items: a
  measurement spec is attacked from BOTH ends of the causal arrow it assumes — the treatment must reach the
  measured path (else **inert**: mis-built, not null — distinct from feasibility), and the measured unit
  must have no capability beyond its intended input that is a **side channel** to the ground truth (else
  **confounded**, not null — a sharpening of instrument defeatability), and every isolation/leakage
  invariant must name a buildable **enforcement mechanism** assigned to a numbered §/PR. Closes the gap
  that cost a ~$417 confounded eval run (field reports `2026-06-27-agent-discovery-d6` /
  `-engine-eval-design`, `2026-06-26-tu-memory-eval-premortem`).
- **The re-cert hunts the fold's own newly-introduced errors** (prompt ⊕ agent, pinned by the
  `newly-introduced` marker; doctrine sharpening 4): the post-fold coherence re-read also re-grounds each
  new/reworded claim the fold added, and re-verifies a pivoted spec's new linchpin against code.
- **The `## Experiment design (Part B)` section** is now stamped (optional, self-contained) into
  `spec-template.md`, and the eval-spec DoR profile gains the **pre-registered analysis plan** axis
  (closing an inherited template-vs-DoR drift the cross-vendor panel surfaced).
- `ADR-0010`: the causal-path & capability audit.

### Changed

- The drift guard pins the MARKERS tuple length at 28 (each new marker lands with its count bump in the
  same change: §1 → 27, §2 → 28). The cross-vendor pre-mortem panel (DeepSeek-R1 + GPT-5.5 + Gemini-2.5-pro
  via OpenRouter, gitignored maintainer tooling) ran again as non-blocking enrichment; GPT-5.5 caught a
  real pre-registration drift the Claude passes missed.

### Fixed

- `check-ready` anchor recognition (A6 / A11 / A12) now accepts **dotfile and extension-less paths**
  (e.g. `.gitignore:19`, `docs/Makefile:5`). Previously the parser required a `name.ext` shape, so a
  dotfile anchor was silently ignored (A6/A11) or rejected as "no resolving `artifact:line`" (the A12
  fold ledger). An anchor path is now recognized when it is path-like — it contains a `.` or `/` — which
  still rejects a bare `N:M` (e.g. a `3:4` ratio). Surfaced by the 0.10.0 self-build's own fold ledger;
  fixed at the root with regression tests.

## [0.9.0] - 2026-06-23

### Added

- **The eval-spec DoR profile gains the experimental-design axes** (`definition-of-ready.md`, Part B) plus a
  **measurement-design** pre-mortem directive carried in BOTH `pre-mortem-prompt.md` and the bundled
  `pre-mortem-review` agent (pinned by the `unit of analysis` drift-guard marker): estimand + unit of
  analysis; reps / power & the minimum effect worth detecting (a 1-rep delta is noise — a **power** question,
  distinct from 0.8.0 **feasibility**, which asks whether the record supplies the variable at all); blinding +
  held-constant factors; a correctness oracle distinct from "ran green".
- **The subset-of-phases framing** (`docs/doctrine.md` §3 + `apply-method`): a design / experiment / triage
  round runs a named **subset** of the 8 phases (a Decide+Specify subset), the unused phases named-as-skipped,
  not faked. A measurement/experiment spec is a recognized artifact with its own validity bar.
- **A `disconfirming_test` field** in the pre-mortem output contract (prompt ⊕ agent, pinned by the
  `disconfirming` marker): each predicted failure mode names the cheapest observation that would retire it —
  distinct from `smallest_fix` (prevents the mode) and from stress-test-predictions (attacks the spec's claims).
- `ADR-0009`: keel beyond the multi-PR wave.

### Changed

- The drift guard pins the MARKERS tuple length at 24 (each new marker lands with its count bump in the same
  change). The cross-vendor pre-mortem panel (OpenRouter, gitignored maintainer tooling) joined the release
  pre-mortem for the first time this release, as non-blocking enrichment.

## [0.8.0] - 2026-06-19

### Added

- The pre-mortem grounding directive reaches two steps further, carried **byte-identical** in BOTH
  `pre-mortem-prompt.md` and the bundled `pre-mortem-review` agent, each pinned by a distinctive marker
  in the drift guard: **generated-artifact behavior on the target** (a claim about how a generated
  artifact behaves — generated SQL/DDL, a rendered template, codegen output — is unverified until that
  output is executed or parsed on the real target/dialect; reading the generator's source is a
  hypothesis, flagged unverified-offline by the read-only reviewer), and **feasibility-grounding first**
  (before hardening internal validity, ground the study's headline against the empirical record it needs
  — prior-run data/ledger; a null short-circuits the round). The feasibility axis also lands as a DoR
  Part-B eval-spec item (`definition-of-ready.md`).
- The pre-mortem output contract: the read-only agent **RETURNS** its findings ending with a
  machine-greppable `PREMORTEM-VERDICT: <token>` line, and **the caller folds and records** (the agent
  cannot write) — clarified in the agent, the prompt, and `commands/keel-premortem.md`.
- `ADR-0008`: the grounding directive reaches the generated and the feasible.

### Changed

- The **Cross-PR generated artifacts** directive is sharpened with the **un-deferrable-when-gated**
  clause: when a freshness gate asserts a committed/generated artifact in sync on EVERY change to its
  source, the regenerate-after-the-last-mutating-PR option does not apply — each PR perturbing the
  source regenerates its slice in that same PR.
- `spec-template.md` records the **ledger-is-first-table** convention; doctrine's sharpening 4/5 and
  two-pass notes carry the generated-output and feasibility grounding clauses.
- The drift guard pins the MARKERS tuple length (now 22) so a marker added to the files but dropped
  from the guard (or vice-versa) is caught.

### Fixed

- **A12 fold-ledger parser over-reach (a false positive):** a non-ledger table sharing the
  `### Fold ledger` subsection span was parsed as ledger rows and demanded an `artifact:line`. A12 now
  reads only the **first contiguous table** in that subsection (`_first_table_rows`).
- The **absent-numbered-sections** error now names the `## Numbered sections` parent AND the `### §N`
  child shape (keeping its `no ` prefix so the CLI template pointer still fires); the A6 anchor error
  teaches repo-root-relative paths, and the A5 "to be created" error teaches that the path must also
  appear in the creating section's body.

## [0.7.0] - 2026-06-17

### Added

- The pre-mortem gains four directives, carried **verbatim and byte-identical** in BOTH
  `pre-mortem-prompt.md` and the bundled `pre-mortem-review` agent, each pinned by a distinctive marker
  in the drift guard (`tests/test_premortem_agent.py`): a **rising-bar / convergence** rule (round ≥2 the
  BLOCKER/MAJOR bar rises — a finding blocks only if it plausibly corrupts the decision the spec gates;
  a round of only nice-to-haves is CERTIFY-with-advisories, not another full round); **source-ground
  capability claims** (any reuse/capability/existence claim is verified against the symbol's source or
  tests, not a consumer API doc alone — the claim twin of 0.6.1's fix re-grounding); a first-class
  **SERIES-pass checklist** (base-branch content reality, per-PR gate × contract-test interactions,
  cross-prompt contract drift); and **instrument defeatability** for eval/experiment specs (the cheapest
  way an agent sidesteps the planted difficulty so the run measures nothing).
- A DoR Part-B eval-spec **instrument-defeatability** item (`definition-of-ready.md`), a sibling axis to
  the 0.6.0 ceiling/floor discriminating-power item.
- `ADR-0007`: pre-mortem convergence & grounding.

### Changed

- **B1** now records an operator-accepted **CONDITIONAL-CERTIFY**: the verdict passes when its leading
  token is `CERTIFIED` (unchanged) **or** `CONDITIONAL-CERTIFY` paired with a named `Operator:` field —
  the latter passes with a non-blocking **WARN** (a new `warnings` channel on `GateResult`, printed before
  `OK`), never EXIT=1, so a consciously-accepted "ready modulo a named fix" spec is not blocked forever.
  Widen-only: a bare `CERTIFIED` passes exactly as before with no warning; a `CONDITIONAL-CERTIFY` with no
  Operator still fails. `spec-template.md` gains the `Operator:` Verdict field and `definition-of-ready.md`
  describes the widened B1, so the state is recordable end to end. (closes the doctrine↔gate gap)
- The `check-ready` **structural pointer** now fires on an absent OR **malformed-shape** top-level
  structure (an un-numbered heading, a non-bijection manifest, an empty manifest), not only an absent one —
  while staying quiet on a coverage slip or an A5 path-grounding failure (content, not shape; ADR-0006's
  author-loop-quiet decision preserved). The **A12 fold-ledger** error now teaches the accepted form with a
  concrete `path:line` example.
- `docs/doctrine.md`: sharpening 4 gains the source-grounding clause; the convergence operating note gains
  the rising-bar rule + the operator-accepted conditional verdict; the two-pass cadence note records the
  first-class SERIES checklist.

### Origin

- The 2026-06-17 post-0.6.0/0.6.1 field triage (`docs/feedback/2026-06-17-post-061-field-triage.md`, 3
  reports on keel 0.6.1). Spec: `docs/design/2026-06-17-keel-0.7.0-spec.md`, DoR-certified by a two-pass
  blind pre-mortem (DESIGN + SERIES; 2 MAJOR + 8 MINOR folded across 10 findings, both passes resolving
  CONDITIONAL-CERTIFY → CERTIFIED). B1 widens only; `check-ready` was re-run on the 0.7.0 spec after §2/§5
  landed (the N8e re-dogfood rule).

### Routed out / carried

- → the orchestrator (`…`): the program-level convergence budget, the catch-cost telemetry denominator, and the
  orchestrator-constraint SERIES checks (one-sink-per-dataset, base-branch targeting).
- Held at `watch` (single LOW report): the calibration/threshold ceiling-direction eval note (T5b).

## [0.6.1] - 2026-06-15

### Changed

- The pre-mortem **fold step now re-grounds each proposed fix before applying it**: a `smallest_fix`
  is a hypothesis, not an instruction — verify it against the code, since folding a wrong fix verbatim
  ships the bug it named. Carried verbatim in both `pre-mortem-prompt.md` and the bundled
  `pre-mortem-review` agent, pinned by the drift guard (`tests/test_premortem_agent.py`); doctrine
  sharpening 4 gains the clause.

### Origin

- keel-on-keel: the 0.6.0 self-build (`docs/feedback/2026-06-14-keel-0.6.0-self-build.md`) caught a
  DESIGN-pass proposed fix (`certified\b`) with a hyphen-boundary hole that would have shipped the
  `CERTIFIED-NOT`-passes bug if folded verbatim. A sub-threshold refinement (no spec/two-pass
  ceremony, per doctrine §6); extends the verified fold (ADR-0004) and sharpening 5.

## [0.6.0] - 2026-06-14

### Added

- `keel new-spec <path>` — stamps `spec-template.md` as a single-file scaffold (refuses overwrite
  without `--force`), and `check-ready` now appends a one-line pointer to the template when a
  top-level structure is entirely absent (A1/A4/A5) — the on-ramp the field flagged (4 runs to green).
- Pre-mortem **cross-artifact-completeness** directives, carried verbatim in BOTH `pre-mortem-prompt`
  and the bundled `pre-mortem-review` agent: a cross-PR generated-artifact-invalidation bullet (a
  later PR mutates a mirror's source surface → re-run the generator, test the full tree), an
  intent→executable bullet (a test the DESIGN names for the reviewer subset must appear in the
  executable command), and a stress-test-recorded-predictions bullet (a "predicted signal" is a claim
  to attack — could it floor/ceiling?). A DoR Part-B discriminating-power item for eval/experiment
  specs; a `spec-template` release-notes-in-wave Definition-of-Done item; a `doctrine` operating note
  blessing the cross-cutting pre-cut blind audit.
- `ADR-0006`: the adoption surface & cross-artifact completeness.

### Changed

- **A2** matches `acceptance\s+criterion`, so a hard-wrapped `**Acceptance criterion:**` marker is
  found (widen-only; a self-hit in the 0.5.0 build and a field miss).
- **B1** accepts the verdict's leading token (`CERTIFIED` + trailing prose), capturing a hyphenated
  compound whole so `CERTIFIED-NOT` still fails; the error states the bare-token contract (widen-only,
  with a regression test that the hole stays closed).
- `tests/test_premortem_agent.py` rises to distinctive per-directive markers, pinning the new
  directives so the agent ⇄ prompt fidelity invariant holds as the directive set grows.

### Origin

- The 2026-06-14 post-0.5.0 field triage (`docs/feedback/2026-06-14-post-050-field-triage.md`, 5
  reports). Spec: `docs/design/2026-06-14-keel-0.6.0-spec.md`, DoR-certified by a two-pass blind
  pre-mortem (DESIGN + SERIES; 1 BLOCKER + 7 MAJOR + 6 MINOR folded across 14 findings). A2/B1 widen
  only; `check-ready` was re-run on the 0.6.0 spec after they landed (the N8e re-dogfood rule).

### Routed out / carried

- → the orchestrator (`…`): the REVIEW-command-vs-design diff + full-tree generated-mirror freshness; the per-wave
  FIRE release-notes line + predicted-vs-invariant tagging; the eval-run cost denominator.
- Carried (no new field evidence this round): R2 program convergence budget, R3 observational ledger,
  R4 cost-intensity dial, R5 DC4-A disk-truth axis.

## [0.5.0] - 2026-06-13

### Added

- `check-ready` Part A gains two checks (extending ADR-0002/0004; each verified *when present*, so
  existing specs do not retro-break):
  - **A11** — a `path:lo-hi` range anchor must close (string/comment-aware) every bracket it opens,
    so a citation cannot silently truncate a collection literal. Single-line `path:line` anchors
    stay A6; both now share an extracted `_resolve_anchor` helper (a behaviour-preserving refactor).
  - **A12** — when a `### Fold ledger` sub-table is present in the certification block, every row's
    `artifact:line` confirmation anchor must resolve (it records the fold against a real line; the
    fold's correctness stays Part B).
  - **R1** — a certification that *claims* a non-trivial fold must carry a `### Fold ledger` with >=1
    resolving row (a deliberate DoR tightening, **not** verify-when-present; a clean certify dozes) —
    closes the DC3 "skip the ledger by omission" hole at the gate (ADR-0005).
- `keel --version`; `check-ready --structure-only` (Part A only, for the author loop).
- `tests/test_premortem_agent.py`: a drift guard holding the bundled `pre-mortem-review` agent and
  `pre-mortem-prompt.md` to a shared contract-marker set (the `agent ⇄ prompt fidelity` invariant).
- `ADR-0005`: the verification spine.

### Changed

- The bundled `pre-mortem-review` agent is rewritten to carry the current contract (structured
  findings, grounding-of-referents, verified fold) — it had drifted back to the 0.2.0 "top 5" prose,
  so the plugin's out-of-box pre-mortem lagged keel's own doctrine.
- `pre-mortem-prompt` gains the DC1/DC2/DC3 directive layer (ground the verification incl. a
  verifier's own script; staged-files × in-place-gates and diff-shape × lint; the per-finding fold
  ledger + class-not-instance scope) and an operational convergence / stopping rule.
- `spec-template` gains anchor-range guidance, a `### Fold ledger` block, a `Reviewed against:` SHA
  field, and removal/retype + counting guidance; `definition-of-ready` documents A11/A12; `doctrine`
  gains sharpening 5 (ground the verification, model the mechanical consumers, verify the
  transformation) plus the two-pass-cadence, convergence, and cost-of-defect notes.

### Origin

- The 2026-06-13 post-0.4.0 field triage (`docs/feedback/2026-06-13-post-040-field-triage.md`, 19
  reports) + a four-lens review distilled the residual misses to three root causes (DC1/DC2/DC3) and
  a keystone agent-drift defect. Spec: `docs/design/2026-06-13-keel-0.5.0-spec.md`, DoR-certified by
  a two-lens blind pre-mortem (4 BLOCKER + 7 MAJOR + 5 MINOR folded). Each new gate ships a
  regression test; `check-ready` was re-run on the 0.5.0 spec after the checks landed (FM-6 re-dogfood).

### Routed out / declined

- → the orchestrator (`…`): silent engine-loss + the watchdog, the cost model, scaffold employer-identity defaults.
- Held at `watch`: N6b cardinal-vs-enumeration lint (false-positive risk). Deferred as a standalone
  repo script: N9a publish-readiness sweep (repo tooling, not a method gate — thinness, ADR-0003).

## [0.4.0] - 2026-06-09

### Added

- `check-ready` Part A gains three checks (extending ADR-0002; each verified *when present*,
  never required, so existing specs do not retro-break):
  - **A8** — every bare intra-spec `§N` reference resolves to a numbered section; skips
    sub-decimal `§N.M`, `###` heading lines, and doc-cued refs ("doctrine §6"). The `§` glyph
    is reserved for a spec's own sections (§3).
  - **A9** — every `**Model-on:**` / `**Reuse:**` reference resolves: the path exists and, for
    `path::symbol`, the symbol is a top-level def/class/assignment or `__all__` entry (§2).
  - **A10** — when a spec carries an Enforcement-status table, no prose may claim an invariant
    "enforced"/"guaranteed" while its row is review-only/planned/absent (§4).
- `spec-template` gains the `**Model-on:**`/`**Reuse:**` notation, an Enforcement-status table,
  and a `Post-fold coherence:` certification field.
- `ADR-0004`: structured pre-mortem findings & the verified fold.

### Changed

- `pre-mortem-prompt` emits a structured findings list (`id`/`severity`/`evidence`/
  `smallest_fix`/`target_section`), folds from it mechanically, then runs a post-fold coherence
  re-read + a fold-consistency rule; the "top 5" cap is lifted to all BLOCKER/MAJOR + notable
  MINOR; grounding-of-referents directives added (§1).
- `definition-of-ready` documents A8/A9/A10, the two conventions, and the post-fold step;
  `doctrine` gains a "ground referents, verify the fold" sharpening (§5).

### Origin

- The 2026-06-09 backlog triage (`docs/feedback/2026-06-09-backlog-triage.md`) — the "spine"
  slice (clusters T1, T4, T5, T8d). Spec: `docs/design/2026-06-09-keel-0.4.0-spec.md`, DoR-
  certified by a blind pre-mortem (3 BLOCKER + 3 MAJOR + 2 MINOR folded). Each new gate ships a
  regression test in `tests/test_check_ready.py`; the dogfood (`check-ready` on the 0.4.0 spec)
  was re-run after the checks landed and stays green.

## [0.3.0] - 2026-06-06

### Added

- `check-ready` code-grounds a spec's claims: backticked `path:line` anchors must resolve
  (file + line exist) and any quoted snippet must match the file (§1); a cited
  `docs/adr/NNNN-slug.md` must use a number free on the base or naming that exact ADR (§2).
- `spec-template` gains an explicit "Gate commands" field and an anchor / next-free-ADR
  convention (§2).
- `ADR-0003`: keel thinness & consumer-agnosticism — feedback flows up, residue is declined
  not tracked, doctrine names roles with tools as reference bindings, `budget_drift`/`bindings`
  stay deferred with their stubs + contract intact (§7).
- A validation-experiment design (`docs/design/2026-06-06-keel-validation-experiment.md`) for
  the still-pending controlled test (§5).

### Changed

- Doctrine §6 "when to use" is now a countable, blast-radius-keyed trigger (≥5 PRs, a
  ≥~50-dependent chokepoint, additive-on-a-shared-contract, a boundary crossing, or a
  >1-quarter lifetime), not the vague "large, cohesive, long-lived" (§3).
- Gate-integrity standard: a tool-wrapping gate must assert the tool ran to completion, not
  just error-count ≤ baseline; DoD + review-checklist + CONTRIBUTING carry it, with the
  gate-decay / ships-a-test / fail-closed-triage conventions (§4).
- Doctrine §1 value claim recalibrated to "validated on three governed waves; controlled
  experiment pending" (§5); a third sharpening records feedback-flows-up + method/engine
  separate ledgers (§6); doctrine §4 + concepts read role-first (§7).

### Origin

- The 2026-06-05 review-panel triage (Clusters 2–5) + the 2026-06-06 field-feedback waves
  from a production consumer (triage findings F1–F5). Spec DoR-certified by a blind
  pre-mortem (development history kept local).

### Notes

- `bind-check` and `budget-drift` remain stubs (ADR-0003 defers them; contract intact).

## [0.2.1] - 2026-06-05

### Fixed

- `/keel-check-ready` invoked `uvx --from . keel`, which assumed the shell was inside
  the keel repo and broke when run from another project; it now calls the installed
  `keel check-ready` CLI directly — the plugin works cross-project.
- `apply-method` skill listed only 6 of the 10 templates `keel init` copies; it now
  describes the full kit.
- `pyproject.toml` bounds the `uv_build` backend (`>=0.5,<0.12`), silencing the
  unbounded-requirement build warning (note: current `uv-build` is 0.11.x, so the
  bound is `<0.12`, not the `<0.11` the warning suggested).

## [0.2.0] - 2026-06-05

### Added

- `keel check-ready`: the Definition-of-Ready gate is now real (`check_spec_ready`).
  Part A asserts well-formedness — numbered sections; non-trivial acceptance criteria;
  no `TBD`/`TODO`/`FIXME`/`???`; a PR↔section bijection with full coverage;
  concept→module paths that exist or are "to be created" and claimed by a section.
  Part B (B1) requires a recorded blind pre-mortem certification, so the gate never
  passes on structure alone.
- `ADR-0002`: DoR gates well-formedness, not correctness; correctness is externalized
  to a required, non-author pre-mortem certification (a `## Pre-mortem certification`
  block, now in `spec-template.md`).

### Changed

- `definition-of-ready.md`: Part B reworded from "a reader signs" to "a fresh,
  non-author reviewer certifies, with evidence"; the pre-mortem promoted Recommended →
  required; the "symmetric to the Definition of Done" framing dropped.
- `pre-mortem-prompt.md` now writes the certification block and is required;
  `doctrine.md` §7 updated to match.
- `cli`: `check-ready` maps a missing spec to exit 2 (not runnable), distinct from
  exit 1 (violations); stdout/stderr are forced to UTF-8 so non-ASCII violation
  labels (→, ↔) print on a legacy cp1252 console instead of crashing.

### Origin

- Cluster 1 of the 2026-06-05 design review-panel triage
  (`docs/feedback/2026-06-05-review-panel-triage.md`). Clusters 2–5 remain queued.

### Notes

- `bind-check` and `budget-drift` remain stubs (interface pinned by contract tests).

## [0.1.0] - 2026-06-05

### Added

- Initial scaffold: repo-that-is-a-plugin-with-engine (mirrors the series orchestrator it was built beside, `…`).
- `keel` CLI: `check-ready`, `bind-check`, `budget-drift` (stubbed) and `init` (real).
- Claude Code plugin: `apply-method` skill, `/keel-*` commands, `pre-mortem-review` agent, template kit.
- Doctrine + docs ladder; ADR log (ADR-0001); feedback intake; CONTRIBUTING.

### Notes

- Gate algorithms are stubbed (interface pinned by contract tests); logic lands in a later
  release via the feedback → triage → release loop.
