# The work register

A **work register** is a folder that holds, one small file per fact, what sessions recorded about
the work of a program: the program was opened, a series got its code, a question was asked of the
owner, he answered, a series changed state. Each file is an **entry**. The owner is the person the
work is done for, who answers the questions it raises.

Entries are written with `keel record`. Two commands read them: `keel status` builds a program's
status page, and `keel legend` says what a code stands for. The register holds what sessions
recorded and nothing else: a fact no session wrote down is absent from it.

This page describes the format, `work-register/v1`, and how keel writes and reads it. The reader is
`src/keel/work_register.py`, and a test compares the tables below with it.

## Layout

```
<root>/
  register.toml          optional: the rules of this register
  PARSE/
    entries/             one JSON file per entry
      20261220T141530482Z-decision-3f9a1c2e.json
    codes/               one empty file per code given out: PARSE-S1, PARSE-D3
    STATUS.md            the generated status page
```

Each program has one folder, named by its **prefix**: a capital letter, then one to seven capital
letters or digits. The names Windows keeps for devices (`CON`, `PRN`, `AUX`, `NUL`, `COM1` to
`COM9`, `LPT1` to `LPT9`) are refused on every system. The program folders of a root are its list
of prefixes.

A series has a code such as `PARSE-S2`, the second series of the program `PARSE`, and a decision
one such as `PARSE-D3`. A code is given once and is never given again, not even after its entry is
voided.

## An entry

An entry is one JSON object in one file: UTF-8 without a byte-order mark, line feeds, and
characters outside ASCII written as themselves. It is written once and never edited. A mistake is
fixed by a later entry of kind `correction`.

Every entry carries these fields:

| Field | What it holds |
|---|---|
| `schema` | `work-register/v1` |
| `id` | the file's name without `.json`: the time of writing in UTC to the millisecond, the kind, and eight random hexadecimal digits |
| `kind` | one of the kinds below |
| `program` | the prefix of the program |
| `by` | who wrote it, up to 80 characters: a session's name or a person's |
| `happened_on` | optional: the day the fact happened, written `YYYY-MM-DD`, when that is not the day of writing |
| `refers_to` | for each code the entry names, the id of the entry it means; the command adds it, and an entry that names no other has none |

The date of an entry is its `happened_on` when it has one, and the day of writing otherwise. It
changes only the date that is shown, never the order of the entries.

An entry names others by a code in four fields: `replaces` of a `correction`, `decision` of an
`answer`, `series` of a `state` and `blocks` of a `decision`, the last three also inside the `entry`
of a `correction`. The code is what is printed, and `refers_to` decides which entry is meant:

```json
{"decision": "PARSE-D3", "refers_to": {"PARSE-D3": "20261220T141530482Z-decision-3f9a1c2e"}}
```

This answer stays with that question whatever other file shows `PARSE-D3` later. In a `correction`
the one `refers_to` also has the codes of its `entry`. A code that has no entry has no line there,
nor has an id or the name of a file in `replaces`.

A program other than keel that writes entries keeps four more rules. A line of `refers_to` is only
for a code the entry names, or the whole file is left out. The number of a code has no leading zero
and at most nine digits. No field is written twice in one object. And a new code takes a number
above every one the program shows: in the names in `codes/`, in the entries, and in what the entries
name.

### The kinds

| Kind | What it records | Its fields | Code | Who writes it, and when |
|---|---|---|---|---|
| `program` | the program was opened | `name` (up to 60 characters); `summary` (up to 400): what it is, and what was done before the register began; `governed_by`: the document that governs it | the prefix | the session that supervises the program, once |
| `series` | a series of the program | `name` (up to 60); `summary` (up to 160); optional `spec` | `<PREFIX>-S<n>` | the session that writes the series' spec, before the spec is reviewed |
| `decision` | a question asked of the owner that outlives the exchange that asks it | `name` (up to 60); `context`: what is decided and what for; `example`: one concrete case; `terms`: a list, possibly empty, of the specialised words and codes the text uses, each a `term` and what it `means`; `options`: two or more, each a `label` of its own, never `other` or `none`, and a `text`; `recommendation`: an `option`, which is a label or `none`, and a `reason`; `if_it_waits`: what happens while there is no answer; optional `blocks`: the codes of the series that wait on it; optional `risk`: what stays exposed while it waits; optional `cites`: a `document` and the `label` it gives the question there | `<PREFIX>-D<n>` | the session that asks, before the question goes into a message |
| `answer` | what became of a question | `decision`: its code; `outcome`: `chosen`, `returned` or `withdrawn`. For `chosen`: `option`, a label of the decision, with `option_text`, the text that option had when the answer was written, which the command adds; or `option` as `other`, with a `text` (up to 160) in its place. For `chosen` and for `returned` (the owner sent the question back without choosing): `words`, what he said, verbatim, or `words_at`, the document and line that hold it, or both. For `withdrawn` (the question is no longer asked): `reason` (up to 160) | none | the session that reads the answer, before it acts on it |
| `state` | a series changed state, or went on in the same one | `series`: its code; `state`: `planned`, `active`, `waiting`, `done` or `dropped`; `evidence` (up to 160): a pull request with its repository, a commit or a file, or for `waiting` what the series waits for, such as the code of a question; `note` (up to 160), which `waiting` and `dropped` need, and which a new entry also needs when it repeats the current state | none | the session that makes the change, in the same act; for a series that stays `active`, the session that merges one of its pull requests or closes one of its phases |
| `term` | a name for a label that another document defines | `code`: the label exactly as the document writes it (up to 40), one per program; `name` (up to 60); `where`: the document that defines it | none given: the label belongs to its document | the session that first uses the label in a message to the owner |
| `correction` | an earlier entry was wrong, or cannot be read | `replaces`: the id of an entry, the name of a file without `.json`, or a code; `reason` (up to 160); optional `entry`: the whole fields of the corrected entry | none | any session that finds the mistake; after a `returned` answer, the session that recorded it, before the question is asked again |

The plugin's `work-register` skill carries the rule of who records what, and when, to
sessions. This table is its source.

Every text field is a single line that is not blank. Only `words` may have several lines. The
lengths are counted in characters. An optional field with nothing to say is left out.

A field is plain prose, and the status page prints it as it was written, without escaping it. A
viewer that renders the page reads a leading `#` or a `<name>` in a field as markup, and a code
fence or an HTML comment that a field opens and does not close hides what follows it. A control
character in a field is written to the page as given.

A question needs a `decision` entry when it blocks a series, when it leaves something exposed
while it waits, or when the session may end before the answer comes. A go-ahead asked and answered
in one exchange needs none. Only what is the owner's to decide, and is being put to him, takes
one. A technical choice whose recommended option already applies takes none, also when he may
veto it. The owner's words live in one place: where a document of the program
already holds them, the answer carries `words_at`; otherwise it carries `words`. keel does not check
that an answer's words are the owner's; `by` says who recorded them.

An example:

```json
{
  "schema": "work-register/v1",
  "id": "20261220T141530482Z-decision-3f9a1c2e",
  "kind": "decision",
  "program": "PARSE",
  "code": "PARSE-D3",
  "by": "tokenizer session",
  "name": "Which grammar the tokenizer follows",
  "context": "The tokenizer can follow the old grammar or the one the new parser will use.",
  "example": "The old one accepts a trailing comma and the new one does not.",
  "terms": [
    {"term": "grammar", "means": "the file that says which texts the parser accepts"}
  ],
  "options": [
    {"label": "a", "text": "The old grammar: nothing breaks today, and the third series fixes the difference."},
    {"label": "b", "text": "The new grammar: two callers change now."}
  ],
  "recommendation": {"option": "a", "reason": "The third series rewrites those callers anyway."},
  "if_it_waits": "The tokenizer series stops at its third task.",
  "risk": "Callers written this month follow the old grammar.",
  "blocks": ["PARSE-S2"],
  "refers_to": {"PARSE-S2": "20261214T090210118Z-series-7be04d19"}
}
```

### Labels that are not codes of the register

The register numbers series and decisions, and nothing else. A rule, a finding or a section keeps
the label its own document gave it. In a message to the owner such a label is written with its name
and its document, or it gets a `term` entry first. [The legend](#the-legend) finds in a text the
register's own codes and the labels that have a `term` entry; it does not search for others.

## Writing an entry

A session writes the fields of the kind as a JSON object in a file, with its own file tool, and
runs `keel record PROGRAM KIND --from FILE --by NAME`. The first entry of a program is its `program`
entry, under a prefix the session chooses; no other kind is taken before it. The input for an answer
holds four fields:

```json
{
  "decision": "PARSE-D3",
  "outcome": "chosen",
  "option": "a",
  "words": "The old grammar is fine for now."
}
```

```bash
keel record PARSE answer --from answer.json --by "tokenizer session"
```

The command adds `schema`, `id`, `kind`, `program`, the code of a series or a decision, `refers_to`,
and the `option_text` of a chosen answer; an input that holds one of them is refused. `by` comes from
`--by` or from the input. `--from -` reads standard input. The command prints the entry's id, its
code and its path, and for a chosen answer the text of the option, so that a wrong label shows.

Before it prints anything, it renders [the status page](#the-status-page) of the program again, so
the page holds the entry even when the output is cut short. For a decision, and for a correction
that gives one a new text, it also prints the decision as the page prints it in full: the session
pastes that into its message to the owner. The last line is the reference line of the page.

A code that two entries hold is refused in each field that takes one, also when one of the two
cannot be read. The message has the id of each, and its name when it can be read. To say which one
is meant, give its id in the place of the code: `replaces`, `decision`, `series` and `blocks` all
take one. In the last three the entry then holds the code, and the id in `refers_to`; `replaces`
keeps the id as it is given. A question cannot block two series that hold one code. Inside the
`entry` of a correction, a code that the corrected entry already names is not refused: it goes on
meaning the same entry.

An entry that breaks the format is refused, and so is one that would add a problem to the program or
make a listed one larger, such as a third entry under a code that two already hold. One problem
refuses nothing: [a name that two hold](#problems-and-their-repairs), when an entry brings it back
without writing the name. The answer to a withdrawn question, or the new state of a dropped series,
whose name another one took meanwhile, is recorded, and the name is then listed. These rules are
checked only here:

- The text of a decision is not longer than `decision.request_max_chars`: its context, example,
  terms, options, the reason of its recommendation, its risk and `if_it_waits`, added up.
- The name of a series or a decision is not that of another series, or of another decision of the
  program. The names of voided entries, of dropped series and of withdrawn decisions are free. A
  `correction` may keep the name its entry has. A name that two hold all the same is listed when the
  entries are read.
- A `state` entry that repeats the current state has a `note`. A series with no `state` entry is
  `planned`.
- The code of a `term` does not have the shape of the register's own codes, and is not the prefix of
  the program.
- A `happened_on`, also the one in the `entry` of a correction, is at most one day after the day of
  the clock in UTC.
- A decision whose latest answer is `withdrawn` takes no `correction` with `entry`. A new question
  is a new decision.

The exit code is 0 once the entry is in place, 1 when the entry is refused, and 2 when the command
cannot run; with 1 and 2 no entry was written. A failure after the entry is in place prints a
warning with the entry's id and still exits 0: do not record that fact again.

An entry is checked against all the others. When one of their files cannot be opened, the command
tries it again for up to two seconds and then exits 2 with the file named. Only a `correction`
without `entry` that names that very file is written all the same, unless the file is the only
`program` entry: that one is opened first. Once it is voided, the file is out of the program and
stops no later entry. A file whose name says it is a `correction` is not voided in this way and has
to be opened first: a correction in force cannot be voided, so it would take effect again once its
file opens.

Several sessions may write to one program at once. A code goes to the one that creates its file, and
an entry appears whole, by one move. A write that is stopped halfway may leave a code with no entry
or a temporary file, which the reader lists [with their repair](#problems-and-their-repairs). An
answer written while another session rewrites its question keeps, in `option_text`, the words the
option had when the answer was written, and the question may show newer ones. Two sessions that
record one name at the same moment both succeed, since neither had read the entry of the other; the
name is then listed with both codes. A write that goes on more than a minute after it took its code,
on a machine that slept for example, writes no entry and exits 2, since another session may have
voided the code by then. The code stays taken, and a `correction` that names it clears it.

An `id` is always later than that of every entry its writer had read. A damaged file counts by its
name until a correction voids it. If the name of a file holds the last time a date can have, no
entry can follow it, and the command exits 2 with the file named until it is voided.

## How the entries are read

The reader goes from a program's folder and a clock to the state of the program: the program, its
series, its decisions, its terms, and a list of problems. It changes nothing in the folder.

- **Order.** Entries are ordered by `id`. Neither the order of the files on disk nor
  `happened_on` changes it.
- **Series.** The state of a series is that of its latest `state` entry; a series with none is
  `planned`. The state began with the first entry of the latest unbroken run that gives it.
- **Decisions.** The latest `answer` decides how a decision stands: answered, returned or
  withdrawn. With no answer it is open. A second `chosen` is a change of answer: the later one
  stands and the earlier one stays in the history. What was chosen is shown in the words the
  answer holds, not in those the decision has now.
- **The option of an answer** is checked against the decision as it stood when the answer was
  written, so rewriting a question makes no earlier answer a problem. A correction that leaves the
  answer with the same decision is checked against that same text, and `keel record` takes the
  `option_text` from it. A correction that moves the answer to another decision is checked against
  that one as it stands when the correction is written, and one that takes it back to a decision it
  was with before, against the text that decision had then.
- **A returned decision** is open again once a later correction replaces its text. Until then it
  still blocks the series it names.
- **A correction without `entry`** voids what it names. The entry leaves the state. Its code stays
  taken, and is known as voided, with the reason. It names an entry in force, a file that was left
  out, a code with no entry, or a correction that is itself listed as a problem.
- **A correction with `entry`** puts new fields in the place of the old ones, under the same code.
  `entry` holds the fields of the entry's own kind, without the code of a series or a decision; the
  one common field it may carry is `happened_on`, and without it the date stays as it was. The
  latest correction of an entry wins. A decision whose latest answer is `chosen` takes none: a new
  question is a new decision.
- **A correction with `entry` that names something the state lacks** is a problem, and what it
  would have changed stays as it was. A decision is the exception: it takes its new text also when
  a series in its `blocks` is lacking, and the problem is then listed by the file of the correction.
- **An entry that names one that was voided** names something the state lacks, and is a problem too.
  Before a series or a decision is voided, void the entries that name it. One that only repeats
  another is not voided: it is taken back, as [its problem](#problems-and-their-repairs) says. A
  decision that is answered or withdrawn is no problem because of a series that was voided, so a
  series that only such decisions block can be voided as it is. It is listed while the series is
  lacking for another reason, such as a damaged file. Once the series is voided, such a decision
  does not wait for an answer again: `keel record` refuses what would open it, and the question is
  asked as a new decision. For example, `PARSE-D1` is answered and blocks `PARSE-S1`, which is then
  voided. When the owner sends the question back, `keel record` refuses the `returned` answer, and
  the session records the question again as a new `decision`, such as `PARSE-D2`.
- **What an entry names by a code** is the entry that `refers_to` gives for it, and no other. It
  never passes to another one with the same code: an answer to one question never becomes the answer
  to another. When that entry was voided, cannot be read, holds another code, is of a kind the field
  does not take or was written later, the code names something the state lacks.
- **When the file of that entry is gone**, its code still counts. It stays given. A `correction`
  that voided the entry by its code stays in effect; one that named its id or its file is listed,
  since it holds no code. Once the code is voided, a question that is answered or withdrawn is not
  listed for blocking it. When another entry holds the code too, voiding the code would void that
  one, so such a question stays listed until the file is put back from a backup. Without a backup it
  stays listed, and its answer stands.
- **A code that two entries hold** is printed with the id of each, except in the list of changes,
  where only the line that records the series or the decision has it. What names one of the two
  stays with that one, on the page and in the legend too.
- **A code with no line in `refers_to`** is read by the rules for what held it when the entry was
  written. That is the first entry that held it, and for a `correction` the only one: when two held
  it, the `correction` is a problem. When the entry that held it cannot be read, or none held it yet,
  it names something the state lacks, whatever is recorded later. A correction with `entry` keeps
  what the corrected entry meant by a code it repeats. This matters for a file written by hand, and
  for a `correction` that clears a code with no entry: if an earlier entry with that code is copied
  in later, from another register, the `correction` voids it.

A limit that belongs to the rules of a register, such as the length of a decision's text, is
checked when an entry is written and never when it is read. The same goes for the note of a
`state` entry that repeats the current state.

## Problems and their repairs

Whatever the reader finds and cannot place is a problem, listed with the file, the code or the name
it is about and its repair. One cause can list more than one problem: an answer to a decision whose
file cannot be read is a problem as well. What was moved or covered by hand may not be found at all;
the end of this section says when, and when a printed repair is the wrong thing to do.

The reader looks at the files in `entries/`, at the names in `codes/` that are codes of the program,
and at temporary files. Any other file in the program's folder or in `codes/` is not listed.

`keel record`, `keel status` and `keel legend` say in one line on standard error that a program has
problems, how many, and that `keel status PROGRAM` lists them. `keel record` says it also when it
refuses the entry, and when it exits 2 because the program is not open. A problem changes no exit
code.

| Problem | What the reader does | Repair |
|---|---|---|
| a file in `entries/` that cannot be opened | tries it again for a quarter of a second, then leaves it out | the operator fixes its permissions |
| a file that is not UTF-8 or not valid JSON | leaves it out | the file is put back from a backup; without one, a `correction` whose `replaces` is the file's name without `.json`, and then the fact is recorded again, with the fields of its last `correction` when it has one |
| a `schema`, a `kind` or a field this keel does not know | leaves it out | a newer keel, which may have written it; or the file is put back from a backup; without one, a `correction` whose `replaces` is the file's name without `.json`, and then the fact is recorded again, with the fields of its last `correction` when it has one |
| a missing, over-long or multi-line field, or a value the format does not take | leaves it out | the file is put back from a backup; without one, a `correction` whose `replaces` is the file's name without `.json`, and then the fact is recorded again, with the fields of its last `correction` when it has one |
| an `id` that differs from the file name, or a `program` that differs from the folder | leaves it out | the file is put back from a backup; without one, a `correction` whose `replaces` is the file's name without `.json`, and then the fact is recorded again, with the fields of its last `correction` when it has one |
| a code held by two entries | keeps both, marked, each with its id | a `correction` voids one of them, named by its id; a series or a decision is then recorded again and takes a new code |
| a name held by two series or decisions | keeps each; the code tells them apart | when they record the same thing, the open questions are corrected first, a returned one together with its new text, so that the one that stays blocks what the repeated one does and none blocks a repeated series; then the repeated one is taken back, a decision by an `answer` with `withdrawn`, a series by a `state` with `dropped`; otherwise a `correction` with `entry` gives one that is not an answered decision another name |
| an entry that names a series, a decision, an option or an entry the state lacks | keeps it out of its place; a decision stays among the decisions, without the series it cannot block | a `correction` voids it, also when it is itself a `correction` |
| a `correction` with `entry` written while the latest answer of the decision it names was `chosen` | keeps the decision as it was answered | a `correction` voids it |
| a second `program` entry | keeps the first | a `correction` voids the second |
| a code file with no entry, older than one minute | lists the code | a `correction` whose `replaces` is the code |
| a temporary file older than one minute | lists the file | the operator deletes it; it was never an entry |
| a program folder with no `program` entry the reader accepts | lists the folder | the program is recorded; when its first file is among the problems, a `correction` then voids that file |
| a file in `entries/` whose name does not end in `.json` | leaves it out | the operator takes it out of the folder |

For an entry that names something the state lacks, the table has the repair of a `correction` that
voids, or that names in `replaces` what the state lacks. The page prints another one for the others:

- **a decision that is open or returned**: a `correction` with `entry`, whose `replaces` is the code
  of the question, or its id when two entries hold the code, gives it again with `blocks` put right.
  The question stays on the page. The file listed is the one that gave the question the text it has
  now, which may be a `correction`;
- **a decision that is answered or withdrawn**: what it names is put right, as listed for it or from
  a backup. The question and its answer stay, and nothing is recorded for them. When the file of a
  series is put back, or voided because there is no backup, the decision is listed no more;
- **an `answer` or a `state`**: a `correction` voids it; then the fact is recorded again, with the
  fields of its last `correction` when it has one. That `correction` may be listed as a problem too,
  and it still holds them;
- **a `correction` with `entry` of an `answer` or a `state` that is in its place**, such as one that
  moved an answer to a decision whose file was lost: a `correction` voids it; then what it corrected
  is corrected again, with the same fields and what they name put right. Until then the answer or
  the `state` stands as it did before. Of several such corrections of one entry only the last has
  this repair, and none has it once a later one took effect.

A **name that two hold** is the same text in two series, in two decisions, or in one of each; a
capital letter, a space at the end or an accent written in another way makes another name. The names
of voided entries, of dropped series and of withdrawn decisions do not count. The page lists the
name with the codes that hold it, while one of them can take another name: two answered decisions
with one name are not listed, because no `correction` rewrites them.

When they record the same thing, the page says which are the repeated ones: all but the decision the
owner answered; when he answered none, all but the one with the lowest number among those he sent
back; when he sent back none, all but the one with the lowest number. Two sessions that read the
page so take back the same one. Read it again just before you do, since an answer may have come
meanwhile. First, the open question that stays gets a `correction` with `entry`, when the repeated
one blocks a series that it does not. Then a repeated question gets an `answer` with `withdrawn`,
whose `reason` names the other, and the owner's words stay in its history. A repeated series gets a
`state` with `dropped`, whose `note` names the other and whose `evidence` can be its code; each open
question that blocks it first gets a `correction` with `entry` that names the other in `blocks`, a
returned one gets it together with its new text, and what was done in it is recorded as a `state` of
the other. Do not void it: that asks for its answers and states to be voided too.

When they are not the same thing, one takes another name. A decision the owner returned opens again
with any new `entry`, so give it a new name only together with its new text; the page says of which
one that holds. Any other `correction` of an entry may keep the name it has.

While a file in `entries/` cannot be opened, put that right before anything else. The file may hold
what another problem lacks: a decision that seems to be missing, or the entry of a code that seems
to have none. A `correction` recorded then would void something sound, and nothing undoes it. In
that time the page prints, for every problem that is repaired by recording something, that the file
comes first.

The same holds while the page lists a file that a newer keel may have written. An answer to a
question in that file is listed too, since this keel cannot read the question. A `correction` would
void what the owner answered, and it would stay void once the file can be read. So the page prints
that the file comes first for every problem that another file can cause. Update keel; only when no
newer one wrote the file is it repaired as a damaged one.

A damaged file that does not show its code needs the same care, but there the page does not say so:
its code is listed as one with no entry. Put the file back first. A `correction` that names the code
would also void the entry once its file is back, and an answer to it would be left with no question.

A temporary file is any file whose name starts with a dot, in `entries/` or in the program's
folder. A code file or a temporary file younger than one minute belongs to a write in progress and
is not a problem. Do not void such a code: the entry that arrives would be voided with it.

A file left out may still show which entry it was, by an id anywhere in its name or by the `id` in
its text. A **copy** is a file left out that shows in this way the id of an entry that can be read,
such as the `… - Copy.json` a file manager makes. It is listed and changes nothing else: the code
goes on naming the entry. To clear a copy, name its file in a correction. When the name and the
text show two ids and neither entry can be read, the name counts.

When the entry's own file is damaged, that file and any copy of it are one entry that cannot be
read. If one of them still shows the code, the code is known with that file, and is not listed a
second time as a code with no entry. The code of a `term` is known in this way only while the file
is a JSON object that still shows that it is a term and which code it has. A correction without
`entry` that names the entry's id, or its code when no other entry holds it, voids the entry with
all its files. A damaged `program` entry holds the prefix in the same way.

A file that does not show which entry it was holds no code. Only a correction that names the file
clears it.

Two entries hold one code when two sessions record one label at the same moment, or when two folders
are merged by hand. What `keel record` wrote for one of them stays with it, also when a file of
either is damaged. An `answer`, a `state` or a `blocks` in a file written by hand, with no
`refers_to`, goes to the first entry that holds the code, even if it was written for the second; and
when a damaged file hides which of the two held the code, it may be taken as naming the other.

A correction may take effect that was refused only because of what a damaged entry said, such as the
rewrite of a question already answered. That holds also when the damaged entry stood behind another
one that is now listed, and when the correction was voided meanwhile. The damaged file is listed.
Put it back from a backup, or without one void it and record its fact again, before you go on.

**When not to follow a printed repair.** The repairs are for a file that was damaged or that a
stopped writer left. keel cannot tell when a whole file was put in the wrong place by hand, and
there the printed repair can lose a fact. Before you void anything, look for these files:

- **Files from another program**, or from another register with the same prefix. They change no
  answer, `state`, `blocks` or `correction` that has `refers_to`, but each code or name that two
  then hold is listed. So is the program's own `program` entry when the other one is earlier: the
  page then has the name and the summary of the other program. One file does harm: a `correction`
  that cleared a code with no entry there voids an earlier entry that holds this code here. A
  `correction` that voided an entry there, copied without that entry, changes nothing here, but the
  list of changes shows its code as voided. Take the files that came from elsewhere out of the
  folder. Do not void an entry of the program for them: that would lose it, and a second `program`
  entry that was voided is not in force again once the other file is gone.
- **A whole entry under another name**, such as `<id>.json.bak`, or in another program's folder.
  Give the file back its name, `<id>.json`, in the folder of its own program. Do not delete or void
  it: the fact is only in that file. The program that lost the file does not list it, since nothing
  in its folder says that the file existed.
- **A file moved over the file of another entry.** The entry that was there is gone, and the file is
  listed because its `id` is not its name. Put both files back from a backup. Do not void the file
  before that: the backup of the entry that was there would then come back voided.

Do not copy, rename or move files in `entries/` by hand.

## The status page

`keel status PROGRAM` builds one Markdown page from a program's entries, writes it as `STATUS.md`
in the program's folder and prints it. `keel record` writes the same page after each entry. Nobody
edits that file: the next render replaces it. The page has these parts, and leaves out a heading
with nothing under it:

1. **The title and a short list**: how many series are in each state, how many decisions wait and
   how many of them block work, how many problems there are, the date of the newest entry, and when
   the page was made. A decision blocks work when at least one of the series in its `blocks` is
   neither done nor dropped.
2. **What it is**: the program's summary and the document that governs it.
3. **Now**: each series that is `active` or `waiting`, with the date its state began, its latest
   entry, and the decisions it waits on. An `active` series is marked when no entry that names it
   (its own, one of its states, a decision that blocks it) is dated within `page.quiet_days` days.
4. **Waiting for you**: the open decisions. Those that block work come first, then those with a
   `risk`, then the others, and inside each group the one asked first. The first
   `page.full_decisions` are printed in full and the rest in one line each. The decisions the owner
   returned are listed apart, because they wait for a new text and not for him. A decision first
   asked more than `page.stale_days` days ago is marked in each of these forms.
5. **What you decided**: the decisions that stand answered, the newest answer first and at most
   `page.decided_max_lines` of them, with a count of the others. Each has the day of the answer, the
   option with its text, or the text of an answer with none of the options, and under it the owner's
   words when they are one line of at most `page.words_max_chars` characters. Longer words are
   replaced by the command that prints them, and an answer that holds only `words_at` gives that
   place. A withdrawn decision is not here: a session closed it, and the owner did not decide it.
   When the file of a later answer is among the problems, this part still gives the one before it.
6. **Changed**: one line for each entry written in the last `page.changed_window_days` days, today
   included, the newest first, and a count of the others. The line of an `answer` or a `state` that
   a later correction voided says so at its end. `term` entries are neither listed nor counted. With
   a window of 0 days only the count is printed.
7. **Next and closed**: the planned series, and how many are done and dropped.
8. **Codes and terms**: each series, decision and `term` of the program with its name and how it
   stands in a few words, a withdrawn decision with its reason and a term with the document that
   defines it. A code whose entry cannot be read is there with its file, unless no file shows the
   code or another entry holds it, as [the legend](#the-legend) says; the file is then only among
   the problems. At most `page.codes_max_lines` are printed, with a count of the others. Closed
   series and settled decisions are left out first, then terms, planned series, the other series,
   returned decisions, open decisions and unreadable codes; inside each group, the one recorded
   first.
9. **Problems**, when there are any, each with its file, code or name and its repair.

A date on the page is the date of the entry, except in the list of changes, which goes by the day
of writing and gives the other date after it when they differ. Dates are taken at
`page.utc_offset`. A line break has no meaning of its own on the page, so it reads the same with or
without a Markdown viewer.

**For a tool that copies the page.** Each part after the title has one heading of the second level.
Its text is a label, so it changes with the register's language. The line just before it is a marker
that never changes and that a Markdown viewer does not show:

```markdown
<!-- keel:section decided -->
## What you decided
```

| Marker | Part |
|---|---|
| `what` | What it is |
| `now` | Now |
| `waiting` | Waiting for you |
| `decided` | What you decided |
| `changed` | Changed |
| `next` | Next and closed |
| `legend` | Codes and terms |
| `problems` | Problems |
| `every-series`, `every-change` | in the long form, in the place of `now` and `changed` |

Find a part by its marker: a whole line that has a line starting with `## ` right after it. The part
goes on to the line before the next marker, or to the end of `STATUS.md`; in printed output the
reference line, the last paragraph, is in no part. The title and its list are the lines before the
first marker. Neither a text of an entry nor a file name can make such a pair, so a field that looks
like a marker or a heading is text of the part it stands in. The parts keep the order of this table,
and one with nothing to say is absent. These names are part of the page's format: a later keel may
add a part with a new name, in lower-case letters and hyphens, and never renames or reuses one. Pass
over a name you do not know.

The page does not say whether an answer was carried out: no entry records that.

`keel status PROGRAM --all` prints a long form and writes nothing: every open decision in full,
every answered one, every change, every series with its state, and every code and term. `keel status` alone prints a few lines for each
program: how many series are active, waiting, planned and done, how many decisions wait and, when
there are any, how many problems there are; then the open decisions, the returned ones, and the
series that went quiet. A program is only named, in the last line, when it has no active, waiting or
planned series, no open or returned decision, and no problem.

The output of `keel status PROGRAM` and of `keel record` ends with a **reference line**: the
program, the path of its page, and the command that prints a code in full. A session puts that line
in its reply. It is not in `STATUS.md`, because the path belongs to the machine.

**When the page is behind.** After it writes the page, the command lists the folder again, and
renders again when a file came or went meanwhile, up to five times. When another program holds
`STATUS.md`, it tries again for up to two seconds. If the page still could not be brought up to
date, the command says so in one warning and its exit code does not change. Without a warning, the
page can be behind for these reasons only:

- the day changed, or the rules changed;
- entries were copied in from elsewhere;
- a `keel record` was stopped after its entry was in place and before the page was;
- an entry file could not be opened during two renders, which take about a second, and can be
  opened now: the page lists it as a problem;
- a file left by a stopped command turned a minute old.

`keel status PROGRAM` renders it again.

## The legend

`keel legend CODE...` prints what each code stands for, whatever its state. A code is one the
register gave, the prefix of a program, or a label with a `term` entry, which is looked for in
every program. It is looked for exactly as given, in the same case: `parse-d3` is not `PARSE-D3`.
What is printed depends on what the code stands for:

- **A decision**: its text as the page prints it in full, how it stands, and each of its answers
  with the owner's words or the place that holds them.
- **A series**: its summary, its `spec`, how it stands, and each state it had, with the date, the
  evidence and the note.
- **A program**: its summary and the document that governs it.
- **A term**: its name and the document that defines it.
- **A voided code**: when it was voided, and why.

After each entry comes its id, which is what a `correction` names. A correction that gave an entry
new fields has a line of its own, with its date and its reason; to correct that entry again, name
the id of the entry and not the one of the correction. When more than one program holds the code of
a term, each is printed with its program. The dates are those of the page: the date of the entry, at
`page.utc_offset`. The output ends with the reference line of each program it showed.

A code whose entry cannot be read is not said to be missing while something still shows the code. It
is printed with the file that holds it. When a code was given out and no file shows it, the line
names the files of its kind that cannot be opened, or says that the write may be in progress, or,
once the code is listed as a problem, gives the repair. When another entry that can be read has the
same code, the legend prints that one and does not say that a second one cannot be read; the
problems list the file.

Nothing shows the code of a `term` when its file cannot be opened, is no longer a JSON object, or no
longer shows that it is a term or which code it has, because a term has no file in `codes/`. `keel
legend` then says that the register does not hold the code, and `--for` does not find it. The code of
a series or a decision is said to be missing in this way only when its file in `codes/` is gone too.

`keel legend --for FILE` reads a text, such as a report or a message, and prints one line for each
code the text cites: the code, its name, and how it stands. `--for -` reads standard input. The
codes the register does not hold come after the others, each on its own line. The last line says
which codes were looked for. A text cites:

- **a code of the register's own shape**: the prefix of a program of the register, `-S` or `-D`, and
  a number. It is not found inside a longer word (`XPARSE-D1`, `PARSE-D1x`, `MY-PARSE-D1`), and what
  follows a hyphen is taken as prose: `PARSE-S2-related` cites `PARSE-S2`. A prefix alone is not
  searched for;
- **the code of a term**, exactly as the entry writes it and as a whole word: with a term `G-14`,
  neither `G-145` nor `G-14.2` cites it. The terms that were voided, or whose entry cannot be read,
  are looked for too.

The exit code is 1 when the register does not hold one of the codes, or when the entry of one
cannot be read; 2 when the command cannot run; and 0 otherwise.

## Where a register is, and its rules

keel looks for a register's folder, its **root**, in three places and takes the first it finds:

1. The environment variable `KEEL_WORK_REGISTER`: a path, or `off`, which turns the register
   commands off on that machine. Use it for a test or a one-off run.
2. The key `root` of the per-machine file `keel/work-register.toml`, under `$XDG_CONFIG_HOME` when
   that is set and under `~/.config` otherwise. Use it to say once where this machine's register is:

   ```toml
   schema = "work-register-machine/v1"
   root = "~/work-register"
   ```

   `root` is the file's only key besides `schema`.
3. The default: `keel/work-register` under `$XDG_DATA_HOME` when that is set, and under
   `~/.local/share` otherwise.

A leading `~/` is the home folder of the account that runs the command. A relative path is
refused, because two sessions in two folders would read it as two registers. An empty variable
counts as unset. The first `program` entry creates the root; nothing else does.

The **rules** of a register are the optional file `register.toml` at its root, so every machine
that reads the register renders the same page:

```toml
schema = "work-register-rules/v1"

[page]
stale_days = 45
utc_offset = "-03:00"
```

A rule the file does not set keeps its default:

| Key | Default | What it rules |
|---|---|---|
| `page.stale_days` | `30` | an open or returned decision first asked longer ago than this many days is marked on the page |
| `page.quiet_days` | `7` | an `active` series is marked on the page when no entry that names it is dated within this many days |
| `page.changed_window_days` | `7` | how many days, today included, the change list covers |
| `page.changed_max_lines` | `15` | the most lines the change list prints before it gives a count |
| `page.full_decisions` | `3` | how many open decisions the page prints in full; the rest take one line each |
| `page.decided_max_lines` | `10` | the most answered decisions the page prints before it gives a count |
| `page.words_max_chars` | `200` | the longest words of the owner the page prints under an answer; with `0` it says nothing about them |
| `page.codes_max_lines` | `40` | the most codes and terms the page prints before it gives a count |
| `page.utc_offset` | `+00:00` | the offset from UTC at which the page's dates and its day boundaries are taken |
| `page.labels` | English | every fixed string of the page but its markers, and of the legend, by key |
| `decision.request_max_chars` | `900` | the most characters a decision's text may hold, its `terms` included |

A number is a whole number, 0 or more. An offset is a sign, hours from `00` to `23`, a colon and
minutes from `00` to `59`. `[page.labels]` sets the labels it names and leaves the others in
English; [the labels](#the-labels) are listed below. A label is one line. It has every placeholder
of its default, such as `{date}`, and no other, and writes any other brace twice. One exception: a
label whose key ends in `_one` may leave out `{count}`.

Either file is TOML in UTF-8. A file with an unknown key, a wrong or missing `schema`, a value of
the wrong type or a label that breaks these rules is refused with the file named: every register
command then exits 2, and none writes anything. A broken symbolic link in the place of either file
counts as an absent file.

### The labels

These are the keys of `[page.labels]`, with their defaults. A key that ends in `_one` is used when
the count is 1, and the one that ends in `_many` for any other count.

| Label | Default | Where it is used |
|---|---|---|
| `named` | `{code} — {name}` | a code with its name, wherever one is printed |
| `named_twice` | `` {code} — {name} (two entries hold this code; this is `{id}`) `` | the same, when two entries hold the code |
| `item` | `{subject}: {text}` | a line that says something of a series or a decision |
| `separator` | `, ` | between the parts of a list |
| `with_note` | `{text}: {note}` | the state of a series, or its last entry, with a note |
| `without_note` | `{text}.` | the same, with no note |
| `title` | `{name} ({program})` | the title of the page |
| `series_one` | `{count} series: {states}` | the count of the series |
| `series_many` | `{count} series: {states}` | the same |
| `no_series` | `No series yet` | in its place when there is none |
| `planned_one` | `{count} planned` | the series in each state |
| `planned_many` | `{count} planned` | the same |
| `active_one` | `{count} active` | the same |
| `active_many` | `{count} active` | the same |
| `waiting_one` | `{count} waiting` | the same |
| `waiting_many` | `{count} waiting` | the same |
| `done_one` | `{count} done` | the same |
| `done_many` | `{count} done` | the same |
| `dropped_one` | `{count} dropped` | the same |
| `dropped_many` | `{count} dropped` | the same |
| `decisions_one` | `{count} decision waits for you` | the open decisions |
| `decisions_many` | `{count} decisions wait for you` | the same |
| `blocking_one` | `, {count} blocks work` | after them, those that block work |
| `blocking_many` | `, {count} block work` | the same |
| `returned_one` | `; {count} was returned and is being rewritten` | after them, the returned ones |
| `returned_many` | `; {count} were returned and are being rewritten` | the same |
| `problems_one` | `{count} problem in the register, at the end of this page` | the count of the problems, when there is one |
| `problems_many` | `{count} problems in the register, at the end of this page` | the same |
| `newest` | `Newest entry {date}. This page shows only what sessions recorded.` | the date of the newest entry |
| `no_entry` | `No entry yet. This page shows only what sessions recorded.` | in its place when there is no entry |
| `no_entry_used` | `No entry could be used; the problems say why.` | in its place when every entry is among the problems |
| `generated` | `Generated {date} {time}. Dates are at UTC{offset}.` | when the page was made |
| `heading_about` | `What it is` | the headings of the page, in its order |
| `heading_now` | `Now` | the same |
| `heading_waiting` | `Waiting for you` | the same |
| `heading_also_open` | `Also open` | the same |
| `heading_returned` | `Returned by you, being rewritten` | the same |
| `heading_changed` | `Changed since {date}` | the same |
| `heading_next` | `Next and closed` | the same |
| `heading_problems` | `Problems` | the same |
| `heading_every_series` | `Every series` | headings of the long form alone |
| `heading_every_change` | `Every change` | the same |
| `governed_by` | `Governed by {document}.` | the document that governs the program |
| `since_planned` | `Planned since {date} ({evidence})` | the state of a series, by the entry it began with |
| `since_active` | `Active since {date} ({evidence})` | the same |
| `since_waiting` | `Waiting since {date} ({evidence})` | the same |
| `since_done` | `Done since {date} ({evidence})` | the same |
| `since_dropped` | `Dropped since {date} ({evidence})` | the same |
| `since_opened` | `Planned since {date}` | a series with no `state` entry |
| `last_entry` | `Last entry {date} ({evidence})` | a later `state` entry of the same state |
| `quiet` | `Gone quiet since {date}; no later entry names it.` | the mark of `page.quiet_days` |
| `waits_on` | `Waits on {decision}.` | an open decision that blocks the series |
| `waits_on_returned` | `Waits on {decision}, returned by you and being rewritten.` | a returned one |
| `first_asked` | `First asked {date}.` | a decision in full: its date |
| `cited_as` | `First asked as {label} of {document}.` | its `cites` |
| `blocks` | `Blocks {series}.` | what a decision blocks, in every form |
| `stale_one` | `Asked more than {count} day ago.` | the mark of `page.stale_days`, in every form |
| `stale_many` | `Asked more than {count} days ago.` | the same |
| `example` | `Example: {text}` | a decision in full: its `example` |
| `words_used` | `Words used: {words}` | its `terms` |
| `word` | `{term} — {means}` | each of them |
| `word_separator` | `; ` | between them |
| `option` | `({label}) {text}` | each option |
| `recommended` | `Recommended: ({label}).` | the recommendation; its reason follows |
| `recommended_text` | `Recommended: ({label}) {text}` | the recommendation of a decision in one line |
| `recommended_none` | `No option is recommended.` | a recommendation of `none`, in both forms |
| `risk` | `Risk while it waits: {text}` | the `risk`, in both forms |
| `if_it_waits` | `If it waits: {text}` | the `if_it_waits` |
| `asked` | `first asked {date}.` | a decision in one line: its date |
| `asked_as` | `first asked {date}, as {label} of {document}.` | its date and its `cites` |
| `returned_on` | `returned {date}.` | a returned decision |
| `how_to_answer` | `` In full: `keel legend <code>`. To answer, give a session the code and the option; it records your words. `` | the paragraph under the decisions |
| `heading_decided` | `What you decided` | the heading of the answered decisions |
| `more_decided_one` | `{count} more that you decided` | the answered decisions that `page.decided_max_lines` leaves out |
| `more_decided_many` | `{count} more that you decided` | the same |
| `your_words_long` | `` Your words are longer than fits here: `keel legend {code}`. `` | under an answer, in the place of words that are too long or take several lines |
| `change` | `{date} · {subject}: {what}` | a line of the change list, and one of the answered decisions |
| `change_program` | `program opened.` | what happened, for each kind of entry; a note or a reason follows |
| `change_series` | `series opened.` | the same |
| `change_decision` | `asked.` | the same |
| `change_state` | `{state} ({evidence}).` | the same |
| `state_planned` | `planned` | the state in a line of the change list, and in the line of a series among the codes |
| `state_active` | `active` | the same |
| `state_waiting` | `waiting` | the same |
| `state_done` | `done` | the same |
| `state_dropped` | `dropped` | the same |
| `change_answered` | `answered, ({option}) {text}` | an answer |
| `change_answered_other` | `answered, with none of the options: {text}` | an answer whose option is `other` |
| `change_answer_changed` | `answer changed to ({option}) {text}` | an answer to a decision already answered |
| `change_answer_changed_other` | `answer changed, to none of the options: {text}` | the same, whose option is `other` |
| `change_returned` | `returned by you.` | an answer that is no choice |
| `change_withdrawn` | `withdrawn.` | the same |
| `change_voided` | `voided.` | a correction without `entry` |
| `change_voided_entry` | `its entry of {date} was voided.` | the same, of a `state` or an `answer` |
| `change_corrected` | `corrected.` | a correction with `entry` |
| `change_corrected_entry` | `its entry of {date} was corrected.` | the same, of a `state` or an `answer` |
| `happened_on` | `It happened on {date}.` | after a change that happened on another day than the day of writing |
| `change_voided_later` | `Voided later.` | at the end of the line of an `answer` or a `state` that a later correction voided |
| `unlisted_one` | `{count} more change in these days` | the changes of the window that `page.changed_max_lines` leaves out |
| `unlisted_many` | `{count} more changes in these days` | the same |
| `earlier_one` | `{count} earlier change` | the changes before the window |
| `earlier_many` | `{count} earlier changes` | the same |
| `other_changes` | `` {counts}: `{command}`. `` | the paragraph that counts what a list leaves out: the changes, the answered decisions, or the codes and terms |
| `closed` | `` Done: {done}. Dropped: {dropped}. `{command}` lists them. `` | the paragraph under the planned series |
| `heading_codes` | `Codes and terms` | the heading of the codes |
| `code_open` | `open` | how an open decision stands |
| `code_returned` | `returned by you, being rewritten` | how a returned one stands |
| `code_answered` | `answered, ({option})` | how an answered one stands |
| `code_answered_other` | `answered, with none of the options` | the same, when the owner chose none of them |
| `more_codes_one` | `{count} more code or term` | what `page.codes_max_lines` leaves out |
| `more_codes_many` | `{count} more codes and terms` | the same |
| `problem` | `` `{where}`: {problem}. Repair: {repair}. `` | a line of the problems |
| `held_by` | `Held by {ids}.` | after a code held by two entries: their ids and names; after a name held by two series or decisions: their codes, with the id of a code that is held twice |
| `name_repeated` | `The repeated one, when they record the same thing: {codes}.` | after them, the ones to take back in that case |
| `name_of_returned` | `Returned by you: {codes}; a new name there comes together with a new text.` | after them, the decisions among these that the owner returned |
| `repair_names_nothing_question` | `` a `correction` with `entry`, whose `replaces` is the code of the question, gives it again with `blocks` put right `` | in place of `repair_names_nothing`, for a decision that is open or returned |
| `repair_names_nothing_settled` | `what it names is put right, as listed for it or from a backup; this question and its answer stay` | the same, for a decision that is answered or withdrawn |
| `repair_names_nothing_fact` | `` a `correction` voids it; then the fact is recorded again, with the fields of its last `correction` when it has one `` | the same, for an `answer` or a `state` |
| `repair_names_nothing_correction` | `` a `correction` voids it; then what it corrected is corrected again, with the same fields and what they name put right `` | the same, for a `correction` that holds the newest fields of an `answer` or a `state` |
| `repair_name_held_twice_apart` | `` a `correction` with `entry` gives one that is not an answered decision another name `` | in place of `repair_name_held_twice`, for a name that only a series and a decision hold |
| `repair_after_opening` | `the file that cannot be opened is put right first, and nothing is recorded for this until then` | in place of a repair that records an entry, while a file cannot be opened |
| `repair_after_newer_keel` | `the file that a newer keel may have written is put right first, and nothing is recorded for this until then` | the same, while a file is listed that a newer keel may have written |
| `repair_no_program_newer_keel` | `` a newer keel, which may have written its first file; or the program is recorded; when its first file is among the problems, a `correction` then voids that file `` | the same, for a program with no `program` entry the reader accepts |
| `with_ids` | `{text} ({ids})` | the legend: what an entry recorded, with its id; a problem: a code that is held twice, with its id |
| `stands` | `How it stands: {text}` | the legend: a series or a decision in full |
| `stands_open` | `open, first asked {date}.` | how an open decision stands |
| `your_words` | `Your words: {words}` | the `words` of an answer, in the legend and under a line of the answered decisions |
| `your_words_at` | `Your words are in {place}.` | its `words_at` |
| `spec` | `Spec: {document}.` | the `spec` of a series |
| `defined_in` | `Defined in {document}.` | the `where` of a term |
| `not_held` | `{code}: the register does not hold this code.` | a code that is missing |
| `unreadable` | `` {code}: its entry cannot be read (`{file}`). `` | a code whose entry is in a file that was left out |
| `given` | `{code}: given out, and its entry cannot be read.` | a code with no entry that could be read; one of the next two, or the problem, follows |
| `given_in_files` | `It may be in a file that cannot be opened: {files}.` | the files of its kind that cannot be opened |
| `given_in_progress` | `The write may be in progress.` | a code given less than a minute ago |
| `of_program` | `{subject} (program {program})` | the code of a term, when more than one program holds it |
| `looked_for_one` | `Looked for the codes of {programs} and for {count} term. Other labels are not checked.` | the last line of `--for`, by the count of the terms |
| `looked_for_many` | `Looked for the codes of {programs} and for {count} terms. Other labels are not checked.` | the same |
| `looked_for_nothing` | `Looked for no code, because the register holds no program. Labels are not checked.` | the same, in a register with no program |
| `program_line` | `{program}: {series}; {decisions}` | a program in the list `keel status` prints |
| `problems_here_one` | `; {count} problem in the register` | after it, the count of the problems, when there is one |
| `problems_here_many` | `; {count} problems in the register` | the same |
| `nothing_running` | `Nothing running or waiting: {programs}.` | the last line of that list |
| `no_program` | `The register holds no program yet.` | in place of the list when it is empty |
| `reference` | `` Page of {program}: {path} (any code in full: `keel legend <code>`) `` | the reference line |

Each kind of problem has two labels more: `problem_` and `repair_`, each followed by the key below.
Their defaults are the first and the last column of the
[table of problems](#problems-and-their-repairs).

| Key | The kind of problem |
|---|---|
| `unopened` | a file in `entries/` that cannot be opened |
| `not_json` | a file that is not UTF-8 or not valid JSON |
| `unknown_format` | a `schema`, a `kind` or a field this keel does not know |
| `bad_field` | a missing, over-long or multi-line field, or a value the format does not take |
| `wrong_place` | an `id` that differs from the file name, or a `program` that differs from the folder |
| `code_held_twice` | a code held by two entries |
| `name_held_twice` | a name held by two series or decisions |
| `names_nothing` | an entry that names a series, a decision, an option or an entry the state lacks |
| `answered_rewritten` | a `correction` with `entry` written while the latest answer of the decision it names was `chosen` |
| `second_program` | a second `program` entry |
| `code_without_entry` | a code file with no entry, older than one minute |
| `temporary_file` | a temporary file older than one minute |
| `no_program` | a program folder with no `program` entry the reader accepts |
| `stray_file` | a file in `entries/` whose name does not end in `.json` |

## Operating a register

### One live folder, and what a copy is for

A register has one live folder, and every session that records writes to that folder. Codes are
unique only among the writers of one folder: two copies that both give codes will give the same
code to two things, and keel does not merge them.

A clone, a synced folder or a backup is a copy, and a copy is for reading. keel runs no git
command. If the live folder is inside a repository, the owner of that repository commits it: the
entries, the code files and the generated `STATUS.md` in the same commit, so that whoever opens a
clone reads a page that matches its entries. No session records in the clone.

### Where to put the folder

Put it on a local disk of the machine where the sessions run, in a place that meets two
conditions:

- the person who reads the page can open `STATUS.md` there with the program they read Markdown in;
- a backup already covers it. The entries are the only record of these facts, and nothing can
  rebuild them; the page can always be rendered again.

The default root is inside a hidden folder that file browsers do not show and some backups leave
out. When that is so on your machine, name another folder in the per-machine file.

### A second account on one machine

Two accounts can write one register. In the per-machine file of each, write the same absolute path
as `root`. Do not start it with `~/`, which is a different folder for each account. Then let both
accounts write to it.

On Linux, make a group both accounts belong to, and create the root with that group, group write
and the set-group-ID bit (the leading `2` below), which gives everything created inside the root's
group:

```bash
sudo groupadd keelwork
sudo usermod -aG keelwork alice
sudo usermod -aG keelwork bob
sudo install -d -g keelwork -m 2775 /srv/keel/work-register
```

Each account logs in again to get the group. Each also needs `umask 002` in the shell that runs
keel, for example in its shell profile: the usual `022` creates files and folders the group can
read and not write. For a register that already exists, put its files right once:

```bash
sudo chgrp -R keelwork /srv/keel/work-register
sudo chmod -R g+rwX /srv/keel/work-register
sudo find /srv/keel/work-register -type d -exec chmod g+s {} +
```

On Windows, give both accounts an inherited rule on the root. `(OI)(CI)` makes the files and
folders inside inherit it, and `M` is the right to modify:

```powershell
icacls "C:\ProgramData\keel\work-register" /grant "alice:(OI)(CI)M" "bob:(OI)(CI)M"
```

### One keel version, and clocks that agree

Every account and machine that writes a register runs the same version of keel. Within
`work-register/v1` a later keel may add an optional field or a kind, and never changes what an
existing one means or takes; anything else needs a new `schema`. An older keel lists an entry that
has such a field or kind as a problem. Update that keel, and do not void the entry.

Each machine keeps its clock synchronised with a time service. An entry always sorts after the
newest one its writer had read, so a clock that runs ahead dates the entries written after it
ahead as well, on every machine, until the true time passes it.

Writing from a second machine over a network share is untested in this version. Record on the
machine that holds the folder.

### Repairing a problem

`keel status PROGRAM` lists each problem of the program with its file, code or name and its repair;
the [table above](#problems-and-their-repairs) has the repair of every kind. Do not edit or delete
an entry file, a damaged one included, except to put it back as it was. There are four kinds of
repair:

- **By the operator, from a backup**: the first one for a damaged file. The operator puts the file
  back as it was, and what named its entry is right again.
- **By a later entry**, for a damaged file without a backup and for almost every other problem: a
  session records a `correction` that names the damaged file, the entry or the code, and then
  records the fact again when it was lost. When the fact had been corrected, the fields to record
  are those of its last `correction`. Several answers of one question that are recorded again are
  recorded in the order they had, since the last one stands. `keel legend CODE` prints the ids of
  the entries behind a code.
- **By the operator, on permissions**: a file that cannot be opened needs the rights described
  under the second account above.
- **By the operator, on leftovers**: a temporary file, whose name starts with a dot, is left by a
  command that was stopped. Once it is listed as a problem, delete it; it was never an entry. A
  file in `entries/` that is not `.json` is moved out of the folder.

A missing `program` entry is repaired by recording the program.

### When a command gave no answer

A command can be stopped, or its output lost, before or after its entry was written. Read the page
before you record again: run `keel status PROGRAM` and look for the entry in the list of changes.
If it is there, the fact is recorded; a second entry would only repeat it. If it is not, record it
now. A `term` entry is not in that list: look for its code with `keel legend CODE`.

A code the stopped command had taken without writing its entry is listed as a problem after a
minute, and the new entry takes the next number.
