"""The session-start hook exits 0 when its own output cannot be written (ADR-0022)."""

import json
import os
import subprocess
import sys

from tests.test_session_start_hook import SCRIPT, main_session


def test_output_that_nobody_reads_is_not_a_failure(tmp_path):
    env = {name: os.environ[name] for name in ('PATH', 'SYSTEMROOT') if name in os.environ}
    assert SCRIPT.is_file(), 'hooks/session_start.py is missing'
    process = subprocess.Popen(
        [sys.executable, str(SCRIPT)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=tmp_path,
        env=env,
    )
    assert process.stdin and process.stdout and process.stderr
    # The script writes only after its input ends, so the pipe is closed before it can write.
    process.stdout.close()
    with process.stdin as given:
        given.write(json.dumps(main_session()).encode())
    with process.stderr as errors:
        said = errors.read()
    assert (process.wait(timeout=60), said) == (0, b'')
