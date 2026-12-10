"""Real child processes (tiny local scripts, no AI CLI): env barrier, and tree kill on timeout and on cancel."""

import asyncio
import os
import signal
import stat
import subprocess
import sys
import time

import pytest

from cross_debate.runners.base import BaseRunner, RunnerError


def wrapper(folder, python_code):
    """Like an npm .cmd wrapper: a shell script that starts a separate python child."""
    child = folder / "child.py"
    child.write_text(python_code)
    if os.name == "nt":
        path = folder / "cli.cmd"
        path.write_text(f'@echo off\r\n"{sys.executable}" "{child}" %*\r\n')
    else:
        path = folder / "cli.sh"
        # The exit line keeps sh from exec-ing the child (so it stays a grandchild, as under an npm shim)
        # and passes on the child's exit code; nothing else may be printed, or it would join the answer.
        path.write_text(f'#!/bin/sh\n"{sys.executable}" "{child}" "$@"\nexit $?\n')
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


class ScriptRunner(BaseRunner):
    name = "script"

    def command(self, exe):
        return [exe]


def test_partner_gets_anti_loop_env_and_stdin(tmp_path):
    exe = wrapper(tmp_path, "import os, sys\nprint('VERDICT:', os.environ['CROSS_DEBATE_ACTIVE'], sys.stdin.read())")
    answer = asyncio.run(ScriptRunner().run(exe, "ciao è", str(tmp_path), 30))
    assert answer == "VERDICT: 1 ciao è"


def test_nonzero_exit_raises(tmp_path):
    exe = wrapper(tmp_path, "import sys\nsys.stderr.write('auth failed')\nsys.exit(3)")
    with pytest.raises(RunnerError, match="code 3.*auth failed"):
        asyncio.run(ScriptRunner().run(exe, "x", str(tmp_path), 30))


@pytest.mark.parametrize("stop", ["timeout", "cancel"])
def test_whole_tree_is_killed(tmp_path, stop):
    marker = tmp_path / "alive.txt"
    exe = wrapper(tmp_path, f"import time\ntime.sleep(4)\nopen(r'{marker}', 'w').write('still running')")

    async def go():
        if stop == "timeout":
            await ScriptRunner().run(exe, "x", str(tmp_path), 1)
        else:  # the user presses Stop: the MCP call is cancelled from outside
            await asyncio.wait_for(ScriptRunner().run(exe, "x", str(tmp_path), 60), 1)

    start = time.monotonic()
    with pytest.raises((RunnerError, asyncio.TimeoutError)):
        asyncio.run(go())
    assert time.monotonic() - start < 3.5  # returned before the grandchild would have finished
    time.sleep(5)
    assert not marker.exists(), "the grandchild survived the kill"


@pytest.mark.skipif(os.name == "nt", reason="POSIX quit signals; Windows uses the job object")
@pytest.mark.parametrize("sig", ["SIGTERM", "SIGHUP"])
def test_partner_dies_when_the_server_is_told_to_quit(tmp_path, sig):
    """Quitting the app sends the server SIGTERM: the partner, in its own process group, must stop with it."""
    pidfile = tmp_path / "pid"
    exe = wrapper(tmp_path, f"import os, time\nopen(r'{pidfile}', 'w').write(str(os.getpid()))\ntime.sleep(60)")
    server_code = ("import asyncio, sys\n"
                   "from cross_debate.runners.base import BaseRunner, kill_children_on_exit\n"
                   "class R(BaseRunner):\n"
                   "    name = 'script'\n"
                   "    def command(self, exe): return [exe]\n"
                   "kill_children_on_exit()\n"
                   "try:\n"
                   "    asyncio.run(R().run(sys.argv[1], 'x', sys.argv[2], 60))\n"
                   "except KeyboardInterrupt:\n"
                   "    pass\n")
    server = subprocess.Popen([sys.executable, "-c", server_code, exe, str(tmp_path)],
                              env={**os.environ, "PYTHONPATH": "src"})
    for _ in range(100):  # the grandchild is up
        if pidfile.exists() and pidfile.read_text():
            break
        time.sleep(0.1)
    child = int(pidfile.read_text())
    server.send_signal(getattr(signal, sig))
    assert server.wait(timeout=10) == 0  # unwound cleanly, not killed by the signal
    for _ in range(50):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    os.kill(child, signal.SIGKILL)
    pytest.fail("the partner survived the server")


@pytest.mark.skipif(os.name != "nt", reason="Windows job object")
def test_partner_dies_when_the_server_is_killed():
    """The app closed mid-debate kills the server hard: its child (the partner) must not run on."""
    server = subprocess.Popen(
        [sys.executable, "-c",
         "from cross_debate.runners.base import kill_children_on_exit as k; import subprocess, sys, time;"
         "assert k(); c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
         "print(c.pid, flush=True); time.sleep(60)"],
        stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": "src"})
    child = int(server.stdout.readline())
    subprocess.run(["taskkill", "/F", "/PID", str(server.pid)], capture_output=True)  # no /T: only the server
    server.wait()
    time.sleep(1)
    alive = subprocess.run(["tasklist", "/FI", f"PID eq {child}", "/NH"], capture_output=True, text=True).stdout
    assert str(child) not in alive
