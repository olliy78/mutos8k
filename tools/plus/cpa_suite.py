#!/usr/bin/env python3
"""Run the CP/A guest suite tests/test_plus_cpa_*.py in parallel pytest processes.

    python3 -I tools/plus/cpa_suite.py --work DIR [--auswahl kurz|voll] [-j 6] [--split k64=4] [--timeout S] [module ...]

Which selection:
  voll  everything.  REQUIRED after a change of the disk path (disk code of mutoscpa; kernel rk, bio, alloc, iget, nami,
        rdwri, sys3), of the file system tools (mkfs, fsck, icheck, dcheck, ncheck, df, clri) and before a merge or delivery.
  kurz  (default) everything except the long data disk tests (KURZ_OHNE); for all other changes.
Module names (k64, lader, or file names) run exactly those modules.  The summary names every module that was left out.

Every process has its own --basetemp (DIR/tmp/JOB) and log (DIR/JOB.log); the *_ARBEIT variables of the tests are removed,
because they would give processes a common directory.  The tests of a module in MODULES are distributed over several
processes (only for modules whose tests are independent: own tmp_path, no module or session fixtures; --split overrides).
The longest jobs start first (durations of the last run in DIR/durations.json, else MODULES).  The guest environment
(K1520EMU, K1520_PLUS_KERNEL, ...) is inherited; without it tests skip, and the skips are listed in the summary.
Exit code 1: a test failed or errored, a job collected nothing, ran into the time limit or ended abnormally; else 0.
"""
import argparse
import concurrent.futures
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[2]
PREFIX = "test_plus_cpa_"
# module: (rough seconds of all its tests one after the other, processes).  Only the order and the split depend on it; a
# module that is missing here runs as one process.
MODULES = {
    "k64": (1900, 4), "k65": (1800, 4), "k62": (1500, 3), "k8": (1300, 3), "k63": (1100, 3), "l4": (900, 4),
    "k9": (900, 3), "k5": (870, 3), "acht": (840, 3), "k3": (680, 2), "io": (500, 2), "k62c": (500, 2), "l2": (500, 3),
    "k4": (490, 2), "f5": (420, 2), "k66": (400, 2), "lader": (400, 3), "l3": (400, 2), "k62b": (340, 1), "k61": (270, 1),
}
DEFAULT_SECONDS = 120
KURZ_OHNE = ("k63", "k64")         # left out by --auswahl kurz (owner decision 2026-12-22): long data disk tests


def pytest_cmd(*args):
    return [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", *args]


def environment():
    env = {k: v for k, v in os.environ.items() if not re.fullmatch(r"(K\d+[A-Z]?|ACHT|MPLUS)_ARBEIT(_FATAL)?", k)}
    env.setdefault("MUTOS_SYSTEM", "plus")
    env.setdefault("K1520_PLUS", "1")
    return env


def modules(wanted, auswahl="voll"):
    """{name: path} of the modules to run: `wanted` if given, else the selection `auswahl`."""
    all_ = {p.stem[len(PREFIX):]: p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "tests").glob(PREFIX + "*.py"))}
    if not wanted:
        return {n: p for n, p in all_.items() if auswahl == "voll" or n not in KURZ_OHNE}
    names = [pathlib.Path(w).stem.removeprefix(PREFIX) for w in wanted]
    unknown = [n for n in names if n not in all_]
    if unknown:
        sys.exit("unknown module(s): %s" % " ".join(unknown))
    return {n: all_[n] for n in names}


def make_jobs(mods, split, env):
    """[(job name, module name, [pytest selectors])]"""
    jobs = []
    for name, path in mods.items():
        n = split.get(name, 1)
        ids = []
        if n > 1:
            r = subprocess.run(pytest_cmd("--collect-only", "-q", path), cwd=ROOT, env=env, capture_output=True, text=True)
            ids = [ln for ln in r.stdout.splitlines() if "::" in ln]
        if len(ids) > 1:
            n = min(n, len(ids))
            jobs += [("%s.%d" % (name, i + 1), name, ids[i::n]) for i in range(n)]
        else:
            jobs.append((name, name, [path]))
    return jobs


def run_job(job, work, env, limit):
    name, _, selectors = job
    log, xml = work / (name + ".log"), work / (name + ".xml")
    xml.unlink(missing_ok=True)
    cmd = pytest_cmd("-v", "-rs", "--durations=10", "--basetemp", str(work / "tmp" / name), "--junitxml", str(xml), *selectors)
    start = time.time()
    with open(log, "w") as f:
        p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            rc = p.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)        # the process group of this job only (emulators included)
            p.wait()
            rc = "time limit"
    res = {"name": name, "rc": rc, "seconds": time.time() - start, "passed": 0, "failed": [], "errors": [], "skipped": []}
    if xml.exists():
        for case in ET.parse(xml).getroot().iter("testcase"):
            ident = "%s::%s" % (case.get("classname"), case.get("name"))
            if case.find("failure") is not None:
                res["failed"].append(ident)
            elif case.find("error") is not None:
                res["errors"].append(ident)
            elif case.find("skipped") is not None:
                s = case.find("skipped")
                res["skipped"].append("%s: %s (%s)" % (ident, s.get("message"), s.get("type")))
            else:
                res["passed"] += 1
    res["total"] = res["passed"] + len(res["failed"]) + len(res["errors"]) + len(res["skipped"])
    res["ok"] = rc == 0 and res["total"] > 0 and not res["failed"] and not res["errors"]
    return res


def line(r):
    return "%-10s %-4s passed %3d  failed %2d  errors %2d  skipped %2d  %6.0f s%s" % (
        r["name"], "ok" if r["ok"] else "FAIL", r["passed"], len(r["failed"]), len(r["errors"]), len(r["skipped"]),
        r["seconds"], "" if r["rc"] in (0, 1) else "  (exit %s)" % r["rc"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module", nargs="*")
    ap.add_argument("-j", "--jobs", type=int, default=6, help="processes at a time")
    ap.add_argument("--work", required=True, help="work directory (logs, pytest temp directories)")
    ap.add_argument("--split", action="append", default=[], metavar="MODULE=N")
    ap.add_argument("--timeout", type=int, default=14400, help="time limit of one job in seconds")
    ap.add_argument("--auswahl", choices=("kurz", "voll"), default="kurz", help="see above; default kurz")
    a = ap.parse_args()
    work = pathlib.Path(a.work).resolve()
    (work / "tmp").mkdir(parents=True, exist_ok=True)
    env = environment()
    split = {n: parts for n, (_, parts) in MODULES.items()}
    split.update((k, int(v)) for k, v in (s.split("=") for s in a.split))
    past = work / "durations.json"
    weights = {n: sec for n, (sec, _) in MODULES.items()}
    weights.update(json.loads(past.read_text()) if past.exists() else {})
    chosen = modules(a.module, a.auswahl)
    left_out = sorted(set(modules([])) - set(chosen))
    what = "modules given on the command line" if a.module else "--auswahl %s" % a.auswahl
    jobs = make_jobs(chosen, split, env)
    parts = {}
    for j in jobs:
        parts[j[1]] = parts.get(j[1], 0) + 1
    jobs.sort(key=lambda j: -weights.get(j[1], DEFAULT_SECONDS) / parts[j[1]])
    start = time.time()
    results = []
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for f in concurrent.futures.as_completed([pool.submit(run_job, j, work, env, a.timeout) for j in jobs]):
            results.append(f.result())
            print(line(results[-1]), flush=True)
    seconds = {}
    for j in jobs:
        seconds[j[1]] = seconds.get(j[1], 0) + next(r["seconds"] for r in results if r["name"] == j[0])
    past.write_text(json.dumps(dict(weights, **seconds), indent=1, sort_keys=True))

    print("\n== summary ==")
    for r in sorted(results, key=lambda r: r["name"]):
        print(line(r))
    for key, title in (("failed", "FAILED"), ("errors", "ERROR"), ("skipped", "SKIPPED")):
        for r in results:
            for t in r[key]:
                print(title, t)
    for r in results:
        if r["total"] == 0:
            print("NOTHING COLLECTED", r["name"], "(see %s)" % (work / (r["name"] + ".log")))
    bad = [r for r in results if not r["ok"]]
    if left_out:
        print("NOT THE FULL SUITE (%s); left out: %s" % (what, " ".join(PREFIX + n for n in left_out)))
    else:
        print("full suite: all %d modules" % len(chosen))
    print("total: %d jobs, passed %d, failed %d, errors %d, skipped %d, jobs not ok %d, wall clock %.0f s" % (
        len(results), sum(r["passed"] for r in results), sum(len(r["failed"]) for r in results),
        sum(len(r["errors"]) for r in results), sum(len(r["skipped"]) for r in results), len(bad), time.time() - start))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
