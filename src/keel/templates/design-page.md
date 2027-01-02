<!--
The design page: what a change is for and how it works, read by a fresh reader before anyone
specifies or builds it. Filled, it is one to two pages. The check of the page warns above 1,500
words, not counting comments, "Reading" and "Answers".

Place: the folder that the row **Design page** of the method bindings names. With no such row, or no
bindings, where the project keeps its specs, else `docs/design/`. Outside a repository, the
session's working folder. In a public repository, tell the owner before committing a page.

Where the project's documents may name no other tool, this comes first, because this page, the spec
and every saved reading and review name keel:
- Follow the line of the project's instructions that says where working documents stay. With no such
  line, ask the owner of the repository whether these files get an exception or stay out of git, and
  write the answer as that line, naming no tool, in the file that holds the rule or, with none, in
  `AGENTS.md`. Until the answer comes, they stay out of git.
- Out of git, they go to the local folder that the project already has for this or, with none, to
  `docs/design-local/`, never to a folder with documents of the project. A line of the root
  `.gitignore` names it. That line is only in the tree where it was written: in each tree, before a
  file goes there, `git check-ignore <file>` has to print its path. What the project builds from
  `docs/` has to leave the folder out too.
- The record of the base gate, the PR prompts and what `keel init` copies, the bindings sheet
  included, go there as well, and the line that `keel init` adds to `AGENTS.md` comes out after each
  run of it. A file that git already tracks stays where it is until the owner answers; then copy it
  to the folder and `git rm` it.
- Git keeps no copy of that folder. Copy it to the main checkout whenever one of its files changes,
  and always before removing a worktree that has it; copy it to the worktree of each pull request
  when that one is made. A search from the root skips it: name it in searches and in each dispatch.
- The repository gets the result in its own words, in the ADR, the CHANGELOG and the tests, and a
  pull request names the section it builds and says that the spec is not published.

Language: write it in the language its owner reads. These stay in English, because the check reads
them: the headings, the column headers, the labels `Current version read:`, `**Values shipped:**`
and `**Earlier decisions on where these parts live:**`, and the fixed words `yes`, `no`,
`not published`, `none:`, `(recommended)`, `folded`, `refused:`, `Option` and
`Nothing in use changes.`

Cells: a pipe inside a cell is written `\|`, in code too, because GitHub ends the cell at any other.
The last column of the parts table begins with `yes`, `no` or `not published`: `not published` is
the answer in a project that publishes nothing, and in a project that does publish, a part that
stays out of what is published is a `no`. A cell of a question column holds a question, or `none:`
and a reason of three words or more. "Does the replacement work today?" begins with `yes` or `no`:
something removed with nothing in its place is a `no`, and a replacement that lands in the same pull
request as the removal is a `yes` that says so. A `no` in the last column of the parts table, or in
"Does the replacement work today?", asks for a question and not `none:`: in the changes table in its
own row, and for the parts table in the row "One part coming to depend on another". When nothing in
use changes, leave that table without a row and write `Nothing in use changes.` under it. A pipe in
a comment ends the cell too.

Options: exactly one carries `(recommended)`, the one the tables above describe, and one of the
others is much smaller.

Reading: Run `keel check-design` until only the reading is missing, send the page to a fresh reader,
the `design-reader` agent, and save its report with `keel save-reading` before touching the page;
then write the rows of "Reading", change the page and run the check again. "Reading" is the number
of the reading, from 1; "Finding" holds the finding's number alone (`R1`); "What was done" says
`folded`, or `refused:` and the reason. A `folded` is a change to the page or, when it was made in
another file, names that file. A reading may bring twelve findings: give your care to the first six;
the others may be settled with a line each.

Answers: filled when the owner answers. One row per question of the page, in its words, and one row
`Option` with the choice made, whose answer begins with the option's name as its first cell has it,
without the mark; the owner's words may follow. A choice that is not on the page is first added to
"Options". When an answer is a no, change the page to match it: the check shows what the owner
answered, and does not judge it. When the page changed after its latest reading, there is one more
reading after the owner's answers: a P6 or a `WARN:` line says that it changed, and a `note:` line
asks for nothing.
-->

# <name>: design

## Problem

<What is wrong today, for whom, with the evidence. No solution here.>

## How it works

<The steps, in order, as someone using it sees them.>

| Part | What it does | Where it lives | What it reads | Who writes what it reads | Reaches someone who has only what is published? |
|---|---|---|---|---|---|

- **Values shipped:** <each default, and whose it is; a personal limit, path or preference is never a default>
- **Earlier decisions on where these parts live:** <each by link, followed or asked to change; or none>

## What changes or goes away

Current version read: <paths>

| Today | Becomes | Does the replacement work today? | Question for the owner |
|---|---|---|---|

## What else is the owner's

| Kind | Question for the owner |
|---|---|
| Money | |
| Credentials or private data | |
| Public, or hard to undo | |
| One part coming to depend on another | |

## Options

| Option | What it gains | What it loses |
|---|---|---|

## How we will know

<The problem reproduced before and after, and the number that accepts the result.>

## Reading

| Reading | Finding | What was done |
|---|---|---|

## Answers

| Question | Answer, in the owner's words | Date |
|---|---|---|
