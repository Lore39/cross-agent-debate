#!/usr/bin/env python3
"""Test aid for macOS and Linux, not part of the plugin: watch the debate server and its partner CLI live.

Shows which apps are open, every process of a running debate (RAM, CPU) and flags a partner left running
after its server is gone (ORPHAN). Each start and stop also goes to watch_partner.log next to this file.
Disk I/O per process needs root on macOS, so it is not shown. Windows: use watch_partner.ps1.

Run:   python3 tools/watch_partner.py      (or: uv run --no-project python tools/watch_partner.py)
Stop:  Ctrl+C
"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).with_name("watch_partner.log")
SERVER = re.compile(r"^(uv|uvx|cross-debate|python[0-9.]*)$")  # the server runs as uv -> cross-debate -> python
SERVER_ARGS = re.compile(r"cross-debate(\s|$)")
NOT_PARTNER = re.compile(r"^git$")  # the only helper the server itself runs


def snapshot() -> dict[int, dict]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,rss=,pcpu=,time=,args="], capture_output=True, text=True).stdout
    procs = {}
    for line in out.splitlines():
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        pid, ppid, rss, cpu, cputime, args = parts
        procs[int(pid)] = {"pid": int(pid), "ppid": int(ppid), "rss": int(rss), "cpu": cpu, "time": cputime,
                           "args": args, "name": Path(args.split()[0]).name}
    return procs


def debate_tree(procs: dict[int, dict]) -> dict[int, str]:
    """pid -> role for the server processes and everything started below them."""
    kids: dict[int, list] = {}
    for p in procs.values():
        kids.setdefault(p["ppid"], []).append(p)
    roles = {}
    queue = [(p, "server") for p in procs.values() if SERVER.match(p["name"]) and SERVER_ARGS.search(p["args"])]
    while queue:
        p, role = queue.pop(0)
        if p["pid"] in roles:
            continue
        roles[p["pid"]] = role
        for c in kids.get(p["pid"], []):
            child = "child"  # whatever the partner starts: node, its tools, MCP servers...
            if role == "server":
                if SERVER.match(c["name"]) and SERVER_ARGS.search(c["args"]):
                    child = "server"
                elif not NOT_PARTNER.match(c["name"]):
                    child = "partner"
            queue.append((c, child))
    return roles


def main() -> None:
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 0  # 0 = until Ctrl+C
    tracked: dict[tuple, dict] = {}  # (pid, name) -> info; kept after the server dies, so an orphan stays visible
    events: list[str] = []

    def event(text: str) -> None:
        line = f"{datetime.now():%H:%M:%S}  {text}"
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        events.insert(0, line)
        del events[12:]

    event("--- monitor started ---")
    start = time.time()
    while not seconds or time.time() - start < seconds:
        procs = snapshot()
        now = time.time()
        for pid, role in debate_tree(procs).items():
            key = (pid, procs[pid]["name"])
            if key not in tracked:
                tracked[key] = {"role": role, "since": now, "ppid": procs[pid]["ppid"]}
                event(f"START  {role:<7} {key[1]} (PID {pid})")
        rows = []
        for key, info in list(tracked.items()):
            p = procs.get(key[0])
            if not p or p["name"] != key[1]:
                event(f"END    {info['role']:<7} {key[1]} (PID {key[0]}) after {now - info['since']:.0f} s")
                del tracked[key]
                continue
            # an orphan is re-parented (to launchd / init / a subreaper) once its parent dies
            orphan = p["ppid"] != info["ppid"] or p["ppid"] not in procs
            rows.append((info["role"], key[1][:24], key[0], int(now - info["since"]), p["rss"] // 1024, p["cpu"],
                         p["time"], "ORPHAN" if orphan else "ok"))
        apps = {"Claude Desktop": sum("Claude.app/" in p["args"] for p in procs.values()),
                "Antigravity": sum("Antigravity.app/" in p["args"] or p["name"].lower() == "antigravity"
                                   for p in procs.values())}

        out = ["\033[2J\033[H", f"Debate monitor  {datetime.now():%H:%M:%S}   (Ctrl+C to stop, log: {LOG.name})",
               "    ".join(f"{app}: {'OPEN (' + str(n) + ' processes)' if n else 'closed'}" for app, n in apps.items()),
               ""]
        if rows:
            out.append(f"{'Role':<8}{'Name':<25}{'PID':>8}{'Alive s':>9}{'RAM MB':>8}{'CPU %':>7}  {'CPU time':<11}State")
            for r in sorted(rows):
                out.append(f"{r[0]:<8}{r[1]:<25}{r[2]:>8}{r[3]:>9}{r[4]:>8}{r[5]:>7}  {r[6]:<11}{r[7]}")
            orphans = sum(r[7] == "ORPHAN" for r in rows)
            if orphans:
                out.append(f"\n\033[31mWARNING: {orphans} debate processes are still alive without their parent.\033[0m")
        else:
            out.append("\033[32mNo debate running.\033[0m")
        out += ["", "Last events:"] + [f"  {e}" for e in events]
        print("\n".join(out), flush=True)
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
