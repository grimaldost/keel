# ADR-0022: the method starts at the design

- **Status:** Accepted
- **Date:** 2026-12-27
- **Narrows:** ADR-0003 (thinness and consumer-agnosticism), on what keel ships; doctrine §6, on when the method applies
- **Relates to:** ADR-0002 (gates judge form), ADR-0017 (one home for a directive text), ADR-0020 (surfaces reach other harnesses through the adapter)

## Context

Two things were measured on the maintainer's machine in December 2026.

**Sessions do not reach keel on their own.** The counts of this paragraph share one source, the
maintainer's session records and trial runs (maintainer-local, unpublished). Of 20 working sessions
that designed or delivered something and in which nobody named keel, 4 opened it. Fourteen requests
for design work, written in the maintainer's own way and naming no method, were given to fresh
agents with keel installed: 2 of 14 reached it (95% interval 4% to 40%), both because a document of
the repository pointed there. None of 10 small requests did, which is right. The skill's description
was in the agents' list every time; it speaks of setting up a method, running a series and checking
a spec, and none of the requests asked for that.

**When keel is reached, the design is already decided.** The pre-mortem reads a spec, so what the
spec takes as given is not attacked. Two designs of that month show it; both, and the trial on them
below, are (maintainer-local, unpublished). One was specified, certified after six rounds and built
while a part of it depended on what only its author has. The other took away something its user
relied on, and nobody asked them. In a trial, an ordinary fresh review of the first missed the
dependency when it was not told that the work would be published. A reviewer made to sit in the
place of someone who has only what is published found it with no hint, and found the loss in the
second. What such a reader finds and what it does not was measured after this decision, and is in
`docs/evidence.md`.

The thresholds of doctrine §6 (five pull requests, a boundary crossing, a lifetime beyond a
quarter) are read, if at all, when the work is already being decomposed, which is after the
decisions that cost most to undo.

## Decision

keel starts at the design. Within that:

1. **keel says so at the start of a main session.** Its plugin ships one session-start hook that adds
   three sentences to the context: when to start with the `apply-method` skill, that an approved
   design skips the page and goes on to the next step, and what needs none of it. The text has a
   word cap and an off switch, and is meant for main sessions: the script says nothing for an event
   that has either sign of a subagent, a non-empty `agent_id` or a transcript in a `subagents`
   folder. It is the only always-on text keel ships.
2. **A design is one page that a fresh reader attacks before anyone specifies or builds.** The page
   has a fixed form: the problem, the parts and who writes what each one reads, what changes or
   goes away, what else belongs to the owner, the options, and how the result will be known. The
   reader is a bundled agent that did not write the page.
3. **The owner is asked only what is theirs.** The page's own tables say whether anything on it
   belongs to the owner: something they lose or see change, money, credentials, something public or
   hard to undo, or one part coming to depend on another. `keel check-design` reads the tables and
   says so. The answers are written on the
   page, so a later session can tell an approved design from one that waits. With no question for the
   owner, the session goes on and names its choice in its report.
4. **Size decides how much of the method follows.** A question or a fix whose answer is known gets
   nothing. One pull request that leaves a choice open or changes what someone sees or uses today
   gets the page and its reader. Two or more pull requests, a shared format or contract, or a
   chokepoint get the rest: the spec, its pre-mortem and the series review. This replaces the five
   conditions of doctrine §6.

`keel check-design` judges form, as ADR-0002 has it: that the options are there, that a loss
carries its question, that the page is the one that was read. Whether the design is good stays with
the reader and the owner.

**What this does to ADR-0003.** keel is still the connective doctrine and the gates that live
nowhere else: no other tool has a gate between an agreed idea and a spec. The conversation that
turns a vague idea into a design stays with the single-unit discipline (for example a
brainstorming skill), which writes the page when this keel is installed and works as before when
it is not.

## Alternatives considered

- **The sentences alone.** Rejected: they bring sessions to a method that starts after the place of
  the parts is decided.
- **The page and the reader alone, called by the brainstorming skill.** Rejected as the whole
  answer: 10 of the 14 design requests opened neither skill (maintainer-local, unpublished).
- **A better skill description and nothing else.** Rejected as the first piece, kept as part of the
  work: the description was visible in every session and lost to starting the work directly. The
  release measurement has an arm that shows what the new description does without the sentences.
- **A prompt classifier in a hook.** Rejected: a simulation over recorded sessions fired on 11 of
  the 30 that needed it (maintainer-local, unpublished). The sentences leave the judgement to the
  session, which has the request.
- **A line in each user's own instructions file.** Rejected: it helps one user, and keel cannot
  ship it.
- **More directives in the pre-mortem.** Rejected: the pre-mortem reads the spec, at its word cap,
  one step too late.

## Consequences

- **New invariants:** the always-on text is one, capped, switchable and meant for main sessions (the
  script stays silent for an event with either sign of a subagent); the reader's directives live in
  the agent's file and nowhere else; a page goes to the owner exactly when one of its tables holds a
  question.
- Every main session pays for 76 words of context, at its start and after each compaction.
- Before the release, five of five requests for design work started with the method, against none of
  the five on 0.29.0, and none of six small requests did. The four that can be compared cost, taken
  together, at least 3.1 times as much at list price and took at least 5.7 times as long. Whether the
  work comes out better was not measured (`docs/evidence.md`).
- Work of one pull request that leaves a choice open or changes what someone sees or uses today
  pays for a page and at least one reading (twelve readings took 79 to 150 seconds and ended at
  92,575 to 168,784 tokens of context; `docs/evidence.md`).
- The full method now applies from two pull requests. A project that wants the old threshold writes
  it in its bindings.
- keel ships its first hook, which needs `uv` on the machine, as its gates already do.
