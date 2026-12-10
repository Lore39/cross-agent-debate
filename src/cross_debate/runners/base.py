"""Common runner: start the partner CLI in the given folder, send the prompt on stdin, return its answer."""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess

WINDOWS = os.name == "nt"


class RunnerError(RuntimeError):
    pass


def kill_tree(proc) -> None:
    """Kill the CLI and every child it started: an npm .cmd wrapper's node child would otherwise keep the pipes open."""
    if proc.returncode is not None:
        return
    try:
        if WINDOWS:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            os.killpg(proc.pid, signal.SIGKILL)  # own process group, see start_new_session below
    except (OSError, ProcessLookupError):
        pass


_job = None  # kept open for the whole life of the server: closing it is what kills the children
_running: set = set()  # partners alive right now, for _quit


def _quit(_signum, _frame) -> None:
    """SIGTERM/SIGHUP: the app is quitting. By default Python would die on the spot, and the partner, in its own
    process group, would run on with no timeout (the timeout lives in this server). Stop it, then unwind like Ctrl-C,
    so the debate's cleanup also removes its copy of the project."""
    for proc in list(_running):
        kill_tree(proc)
    raise KeyboardInterrupt


def kill_children_on_exit() -> bool:
    """Stop the partner when the app closes mid-debate: the partner runs with full permissions, it must not run on.

    Windows: put this server in a job that kills every process in it once the server is gone, even killed hard.
    Children inherit the job, so call it before starting any. Returns True once the job is set.
    macOS/Linux: the partner has its own process group (see run), so a quit signal is turned into a stop (see _quit).
    An app killed hard sends no signal, but the server's stdin then closes and it shuts down, stopping the partner
    the same way. Only a SIGKILL to the server itself leaves the partner to finish its turn. Returns False."""
    global _job
    if not WINDOWS:
        for sig in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, _quit)
        return False
    if _job is not None:
        return True
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    job = k32.CreateJobObjectW(None, None)
    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if job and k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) \
            and k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):  # 9 = JobObjectExtendedLimitInformation
        _job = job
    return _job is not None  # False: e.g. a parent job forbids it; the timeout still stops the partner


class BaseRunner:
    name = ""
    binaries: tuple[str, ...] = ()  # executable names, without extension
    known_dirs: tuple[str, ...] = ()  # standard install folders, checked after PATH
    client_markers: tuple[str, ...] = ()  # substrings of the MCP clientInfo.name this app sends
    env_markers: tuple[str, ...] = ()  # env vars this app sets in its MCP servers

    def command(self, exe: str) -> list[str]:
        raise NotImplementedError

    def encode(self, prompt: str) -> str:
        return prompt

    def parse(self, stdout: str) -> str:
        return stdout.strip()

    async def run(self, exe: str, prompt: str, cwd: str, timeout: float) -> str:
        env = {**os.environ, "CROSS_DEBATE_ACTIVE": "1"}  # anti-loop barrier 1: the partner's own debate server refuses to run
        try:
            proc = await asyncio.create_subprocess_exec(
                *self.command(exe),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=env,
                **({"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {"start_new_session": True}),
            )
        except OSError as exc:
            raise RunnerError(f"cannot start {self.name} at {exe}: {exc}") from exc
        _running.add(proc)
        try:
            # always stdin: no command-line length or quoting limits on Windows
            out, err = await asyncio.wait_for(proc.communicate(self.encode(prompt).encode("utf-8")), timeout)
        except asyncio.TimeoutError as exc:
            kill_tree(proc)
            await proc.wait()
            raise RunnerError(f"{self.name} did not answer within {timeout:.0f}s (raise timeout_seconds with configure_debate)") from exc
        except BaseException:  # tool call cancelled by the user: stop the partner, do not let it run on
            kill_tree(proc)
            raise
        finally:
            _running.discard(proc)
        stdout, stderr = out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
        if proc.returncode != 0:
            tail = (stderr or stdout).strip()[-1500:]
            raise RunnerError(f"{self.name} exited with code {proc.returncode}: {tail}")
        answer = self.parse(stdout)
        if not answer:
            raise RunnerError(f"{self.name} returned an empty answer")
        return answer
