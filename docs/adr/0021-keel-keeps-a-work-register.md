# ADR-0021: keel keeps a program's work register

- **Status:** Accepted
- **Date:** 2026-12-25
- **Narrows:** ADR-0003 (thinness and consumer-agnosticism), on three clauses: what keel is, the cross-series memory role, and never filing into a consumer

## Context

A person who follows long projects carried out by agents could not tell how a project stood: what
ran, what waited for an answer of his, what had changed in the last days. The reports he got were
long and full of codes he did not remember. The facts existed, but in the memory of the sessions
that learned them, in pull requests and in the text of earlier reports. No file held them in a
form a command could read.

keel already names the scopes of work (task, series, program) and the nouns for them, and its
command line runs without any harness. ADR-0003 keeps keel small: connective doctrine and the gates
that live nowhere else. It names three roles that keel does not re-implement, and warns that keel
could bloat into a fourth by absorbing a neighbour's concerns. One of the three, cross-series
memory, is bound to a consolidating memory store. That role, as the doctrine describes it, carries
lessons from one series to the next (journals, their distillation, doctrine). The state of the
work in progress is a different thing: which series a program has and how each stands, which
questions wait for the owner, what he answered. No role held it.

The owner had said how he divides the tools: the session tool for what belongs to a session, keel
for what belongs to the project, the series runner for state and the machine that moves it, adding
that he might have been imprecise on the last. He was then asked which tool should get the command
that shows how a program stands, described as notes that sessions write in a folder and a command
that builds a page from them, with the price stated: a new decision record in keel, an exception
to its rule of staying small. He chose keel.

## Decision

keel defines one format for the state of a program's work, the work register, and ships three
commands for it: `keel record` writes one entry, `keel status` renders a program's status page,
and `keel legend` prints what a code stands for. Within that:

1. **The data are the consumer's.** A register is a folder the consumer chooses. keel names no
   consumer, sends the data nowhere, and reads a register only while one of its commands runs.
2. **The commands start no other program.** No tool has to call keel either. Where two tools
   meet, the one that reads knows the format of the one that writes, never the reverse.
3. **No new dependency and no harness.** The commands use the standard library and what keel
   already depends on.
4. **A rule is configuration.** A limit that is a rule (how long an open decision waits before it
   is marked, how long a decision's text may be, the page's labels, where the register is) has a
   documented default and can be changed without changing keel.
5. **Nothing is dropped silently.** Every command that reads a register says when it holds
   something keel cannot read, and the status page lists each such problem with its file and its
   repair.

What this record gives keel, in full: a document that describes the format; three modules; three
commands and their rows in the command reference; two small configuration files with their own
schemas, one per machine that says where the register is and one per register that holds its
rules; an edit to the statements about cross-series memory and about what keel is, in the
doctrine and in the concepts page; and four terms in the glossary. It changes no template, no
gate, no part of the vocabulary, and no skill or agent.

What it leaves where it was. The series runner keeps the state of what it runs: the tasks of a
series, their gates, what waits inside a run. The register holds what sessions declared about a
program: that a series exists and whether it is planned, active, waiting, done or dropped, as the
session that changed it wrote. That is state too, at the scale of the program, and it is written
by hand, with no machine that moves it. A program has series no runner runs, and questions no
series owns.

What it narrows in ADR-0003, clause by clause. *keel is the connective doctrine + the gates that
live nowhere else*: keel is now also the format and the three commands of the work register. *The
cross-series memory role*: it keeps lessons, and the state of the work in progress is the
register's. *keel never files into, or tracks the fate of, a consumer*: keel still never reaches
into a consumer on its own. A register's command writes, in a folder the consumer chose, what a
session of that consumer handed it, and keel holds the state of that consumer's series only as
those entries. The rest of ADR-0003 is as it was: keel does not absorb engine concerns or a
consumer's rules, and feedback still flows up only.

## Alternatives considered

- **A page template and a check, with no store.** This is the shape keel would normally take: one
  Markdown file per program that sessions edit, and a command that checks its form. Rejected:
  several sessions edit one program's file at the same time and overwrite each other, a code can
  be given twice, and what the owner said last week is gone once the line is edited.
- **The session tool keeps it.** Rejected: a session tool's scope is one session, and it reaches a
  harness only through that harness's plugin surface. A program outlives its sessions, and the page
  has to be readable where no session runs.
- **The memory store keeps it.** Rejected: the store is built to consolidate lessons. Facts that
  change every day would sit in a tool whose purpose is another.
- **The series runner keeps it.** Rejected: the runner records what it drives, one series at a
  time, and says so. A program holds series the runner does not drive, and questions no series
  owns.
- **A new tool.** Rejected by the owner's choice: a fourth repository, release and install to
  carry three commands, when keel's command line is already on every machine and harness he uses.
- **Scripts in each consumer.** Rejected: the format would differ from one consumer to the next,
  and a tool that wants to read it (a runner's notice, a hook, a catalogue) would have no contract
  to read.

## Consequences

- **New invariant:** a work register is consumer data in a consumer's folder; keel's three
  commands are its only writer in keel, they never transmit it, they start no other program, and
  they report what they cannot read. A reviewer checks that no change makes keel name a consumer
  or send a register anywhere.
- keel grows a function that is neither doctrine nor a gate: it writes and reads data. ADR-0003
  warned against exactly this growth. What keeps the register from being a fourth system is what
  it does not do: it runs nothing between commands, drives no agent, schedules nothing, stores no
  lesson, and its format is open for any tool to read.
- Easier: one page per program, built by a command; a code resolves to its meaning with one
  command in any harness; a tool that wants the facts reads a versioned format. Harder: "just add
  it to keel" has a precedent now. This record does not cover the next step: a further kind of
  entry, a further command, or any reading of another tool's files needs a decision record of its
  own, and each must show that no role holds the thing.
