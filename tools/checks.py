"""Run the README's CK3 checks side by side, as memory allows.

A headless CK3 needs about 4.5 GB. A run starts only while there is room for
it. If memory runs short, this stops its own newest run and tries it again
later. It never touches a game that somebody is playing.
"""
import argparse
import ctypes
from ctypes import wintypes
import re
import shutil
import subprocess
import sys
import tempfile
import time

from .validate import ROOT

ROOM, FLOOR, GAP = 7.0, 1.4, 22   # GB free to start, GB free to stop, seconds between starts
DISK = 6.0      # GB free on the drive before another copy is unpacked
# This tool is in the README too. Running it from here would never end.
SKIP = {"build", "validate", "checks"}


class Memory(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in
        ("physical", "free_physical", "commit", "free_commit", "virtual", "free_virtual", "extended")]


def free():
    status = Memory()
    status.length = ctypes.sizeof(status)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return min(status.free_commit, status.free_physical + 2**31) / 2**30


def commands(text, without_silk=False):
    """Read the checks from the README, so there is one list to maintain."""
    found = [(module, options.split()) for module, options in
             re.findall(r'^python -m tools\.(\w+) --game "\$game"(.*)$', text, re.M) if module not in SKIP]
    if without_silk:
        found = [(module, options) for module, options in found if "--without-silk" in options]
    return found


def tidy(output, finished):
    """Drop the unpacked mod and saves of our own run. Keep the logs of a finished one."""
    for name in set(re.findall(r"build[\\/](v[\d.]+-\d{4}-\w+)", output)):
        profile = ROOT / "build" / name
        if not finished:
            shutil.rmtree(profile, ignore_errors=True)
            continue
        for folder in ("mod", "save games", "shadercache"):
            shutil.rmtree(profile / folder, ignore_errors=True)
        for save in profile.glob("*.ck3"):
            save.unlink()


def read(log):
    log.seek(0)
    output = log.read().decode("utf-8", "replace").strip()
    log.close()
    return output


def stop(process):
    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)


def run(game, jobs, width=3):
    waiting, live, results, last = [(job, 0) for job in jobs], [], {}, 0.0
    try:
        while waiting or live:
            if live and free() < FLOOR:
                job, tries, process, log, _ = live.pop()
                stop(process)
                process.wait()
                tidy(read(log), finished=False)
                last = time.time() + GAP
                print("  memory low, will retry:", *job[1:], job[0], flush=True)
                if tries < 12:
                    waiting.append((job, tries + 1))
                else:
                    results[(job[0], *job[1])] = "no memory"
            for item in live[:]:
                job, _, process, log, began = item
                if process.poll() is None:
                    continue
                live.remove(item)
                output = read(log)
                tidy(output, finished=True)
                results[(job[0], *job[1])] = process.returncode
                print(f"{'ok  ' if not process.returncode else 'FAIL'} {time.time()-began:4.0f}s "
                      f"{job[0]} {' '.join(job[1])}", flush=True)
                if process.returncode:
                    print("\n".join("     " + line[:1200] for line in output.splitlines()[-8:]), flush=True)
            if waiting and len(live) < width and time.time() - last > GAP and free() >= ROOM \
                    and shutil.disk_usage(ROOT).free >= DISK * 2**30:
                job, tries = waiting.pop(0)
                log = tempfile.TemporaryFile()
                process = subprocess.Popen([sys.executable, "-m", "tools." + job[0], "--game", game, *job[1]],
                                           cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
                live.append((job, tries, process, log, time.time()))
                last = time.time()
            time.sleep(.5)
    finally:
        for _, _, process, _, _ in live:
            stop(process)
    failed = [" ".join(key) for key, code in results.items() if code]
    print(f"{len(results)-len(failed)} of {len(results)} checks passed" + (". Failed: " + ", ".join(failed) if failed else ""))
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", required=True)
    parser.add_argument("--only", help="Run checks whose command contains this text, such as business or line")
    parser.add_argument("--skip", help="Leave out checks whose command contains this text")
    parser.add_argument("--without-silk", action="store_true", help="Only the checks without Silk & Silver")
    parser.add_argument("--width", type=int, default=3, help="Most copies of CK3 at once")
    parser.add_argument("--list", action="store_true", help="Print the checks and stop")
    options = parser.parse_args()
    chosen = commands((ROOT / "README.md").read_text(encoding="utf-8"), options.without_silk)
    if options.only:
        chosen = [job for job in chosen if options.only in " ".join((job[0], *job[1]))]
    if options.skip:
        chosen = [job for job in chosen if options.skip not in " ".join((job[0], *job[1]))]
    if options.list:
        print("\n".join(" ".join((module, *extra)) for module, extra in chosen))
    else:
        raise SystemExit(bool(run(options.game, chosen, options.width)))
