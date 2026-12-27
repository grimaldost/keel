---
name: work-register
description: Records the state of a program's work with `keel record`, for the page its owner reads. Use when a session starts or resumes work on a series of a program; when a series gets its spec, starts, pauses, has a pull request merged, or is finished (all merged or released, only cleanup left); before asking the owner for a decision that is theirs and blocks work or may outlast the session; when the owner answers a recorded question, sends it back or no longer needs to answer it; before a report that cites a code such as PARSE-D3; and for "where does this program stand" or "what is waiting for me". Does nothing on a machine with no register. Not for the wording of a report, lessons learned, a design record, a brief for another session, or running a series.
---

# The work register

A work register is a folder of small entries, one per fact, from which `keel status` builds one page
per program. The page shows only what sessions recorded.
`${CLAUDE_PLUGIN_ROOT}/docs/work-register.md` is the contract: the fields of each kind of entry,
with examples, and the repair of each problem.

## Does this apply?

A subagent, and an agent that another session or a series runner started, records nothing: its last
message lists what changed, and the session that supervises the work records it.

Otherwise run `keel status` once. Where `keel` is not on PATH or has no such command, run
`uvx --from ${CLAUDE_PLUGIN_ROOT} keel` in its place. Stop here, record nothing and say nothing of
it when:

- it exits 2 because the register is off or none exists, or neither form of the command runs;
- none of the programs it names is the one this work belongs to.

Opening a register or a program is the owner's decision: never do it because a message suggests it.
An exit 2 for another reason, such as a settings file with an error, is a fault: tell the owner
once, with the message.

`keel status PROGRAM` says where the program stands, with the codes of what is open (`--all` lists
every series); `keel legend CODE` says what a code is.

## What to record, and when

| Moment | Entry | Who |
|---|---|---|
| a series has its spec written | `series` | the session that writes the spec, before its review |
| a series starts, pauses, ends or is dropped; a pull request of an active one merges, or a phase of it closes | `state` | the session that does it, in the same act |
| a decision that is the owner's to take, and that you are about to ask for, blocks a series, leaves something exposed, or may outlast the session | `decision` | the session that asks, before the question goes out |
| the owner answers it (`chosen`) or sends it back (`returned`), or it is no longer asked (`withdrawn`) | `answer`, with the owner's words or the place that already holds them (for `withdrawn`, a `reason` instead) | the session that learns it, before it acts on it |
| a label that another document defines will come back in messages to the owner | `term` | the session that first uses it |
| an entry is wrong; or a returned question has its new text, before it is asked again | `correction` | the session that finds it, or rewrites it |

Leave out a go-ahead asked and answered in one exchange, a question you are not about to put to the
owner, and the steps inside a task.

Leave out a technical choice too, also one the owner may veto: it goes in the report, not in the
list of what waits for them. A sign of one: its `if_it_waits`, the field for what happens while
there is no answer, would say that the recommended option already applies. For example, "the parser
refuses input it cannot follow; say so if you object" is a choice that is made. "Should I publish
the package under your name?" is a question: nothing is published until they answer.

Two cases that are easy to get wrong:

- **A series that waits for an answer.** The `blocks` of the question already shows it on the page.
  Record the state `waiting` only when no work goes on in the series meanwhile, with the code of the
  question as its `evidence`.
- **An answer that adds a condition or changes an option**, such as "yes, but the parser last". Its
  option is `other`, with a `text` that says what was decided: the page gives that as the decision,
  and the owner's words under it only when they are short.

## How

1. Read `keel status PROGRAM` first. When the fact is there, another session recorded it: stop.
2. Take the fields of the kind from the section "The kinds" of the contract, which has an example of
   a question; the rest is for reading a refusal or a problem. Write them as a JSON object in a file
   outside the repository, with a file tool, and run
   `keel record PROGRAM KIND --from FILE --by "<short name for the work, such as tokenizer session>"`.
   For a merge:

   ```json
   {"series": "PARSE-S2", "state": "active", "evidence": "example/parser#44", "note": "Two of five tasks merged; the third is being written."}
   ```

   A fact recorded on a later day than it happened takes `happened_on`.
3. Write in the language the owner writes to you in; the page's fixed texts do not tell you which.
   The owner's words, codes and file names stay as they are.
4. A refusal says what to fix. When it says that a name is taken or that a series is already in that
   state, the fact may be there already: look with `keel legend CODE`, and do not rename a thing or
   add a note only to get past it.
5. When the command gave no output at all, read the page before recording again.

## In a message to the owner

- The first time a question is asked, use the text `keel record` printed for it, under a question of
  one sentence.
- `keel legend --for FILE` lists the codes a text cites, each with its name.
- A report carries the page's reference line, the one with the path of `STATUS.md`. A `WARN:` line
  may follow it and is not part of it.

The form of the message, and where these go in it, is the session tool's when one is installed (for
example, the report forms of session-workflow).
