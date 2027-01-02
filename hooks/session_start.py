"""keel's session-start hook: three sentences for the context of a session (ADR-0022).

`hooks/hooks.json` runs this file when a session starts, is cleared or is compacted. It reads the
event as JSON from standard input and prints one JSON object that carries the text. The text is
meant for main sessions: it prints nothing for an event with either sign of a subagent, when
`KEEL_SESSION_START` is `0`, or for anything it cannot read. It always exits 0 and writes no file.

It runs on whatever Python
`uv run --directory ${CLAUDE_PLUGIN_ROOT} --no-project --no-config` finds, so it uses the standard
library only. Its current folder is the plugin's, and not the session's.
"""

import contextlib
import json
import os
import sys

TEXT = (
    'When work leaves a choice open, changes what someone sees or uses today, or needs more than '
    'one pull request, start with the skill keel:apply-method: a one-page design, read by a fresh '
    'reader, before any spec or code. An approved design skips the page and goes on to the '
    "skill's next step. A question, a fix whose answer is already known, or a task whose brief or "
    'spec already settles the design needs none of it.'
)


def is_subagent(event: dict) -> bool:
    """Either sign is enough: a non-empty `agent_id`, or a transcript under `subagents/`."""
    agent_id = event.get('agent_id')
    if isinstance(agent_id, str) and agent_id:
        return True
    transcript = event.get('transcript_path')
    if not isinstance(transcript, str):
        return False
    folders = transcript.replace('\\', '/').split('/')[:-1]
    return 'subagents' in folders


def main() -> None:
    # Read the event even when the switch is off, so that whoever sends it is not cut off.
    given = sys.stdin.buffer.read()
    if os.environ.get('KEEL_SESSION_START') == '0':
        return
    event = json.loads(given.decode('utf-8'))
    if not isinstance(event, dict) or is_subagent(event):
        return
    output = {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': TEXT}}
    # `json.dumps` escapes everything outside ASCII, so the console's encoding does not matter.
    # Written past Python's buffer: a write that fails is then caught here, and is not retried at
    # exit, where it would change the exit code.
    os.write(sys.stdout.fileno(), json.dumps(output).encode('ascii'))


if __name__ == '__main__':
    # A hook that fails would show an error at the start of a session: say nothing instead.
    with contextlib.suppress(Exception):
        main()
