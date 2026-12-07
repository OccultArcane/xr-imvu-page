#!/usr/bin/env python3
"""Run every check this project has, in one go, stopping at the first failure.

    python tools/check_all.py

Cheapest first: the working tree's line endings (one `git ls-files --eol` call),
then the suites, the local D1 harness last because it starts wrangler and a
database. Each suite's output is captured: a passing suite prints one line, a
failing one prints its output and stops the run, so the exit status is the answer.

The line-ending check is here rather than in a suite of its own because it reads
the repo, not the code: a writer that opens a repo file in text mode on Windows,
or an editor that saves one with CRLF, is caught on the next run instead of on
the next staging.
"""

import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SUITES = [
    ("creator cards", [sys.executable, "tools/test_creator_cards.py"]),
    ("creator lookup", [sys.executable, "tools/test_creator_lookup.py"]),
    ("creator refresh", [sys.executable, "tools/test_refresh_creators.py"]),
    ("hourly refresh", [sys.executable, "tools/test_refresh_hourly.py"]),
    ("worker unit tests", ["node", "--test", "worker/"]),
    ("watcher tests", [sys.executable, "tools/test_track_status.py"]),
    ("description tests", [sys.executable, "tools/test_update_descriptions.py"]),
    ("catalogue walk", [sys.executable, "tools/test_catalogue.py"]),
    ("watcher/Worker parity", [sys.executable, "tools/test_settle_parity.py"]),
    ("local D1 harness", [sys.executable, "tools/check_worker_d1.py"]),
]


def line_endings():
    """(checked, offenders, error) for the tracked text files in the working tree.

    Git decides what is text -- `.gitattributes` marks the pictures and fonts
    `binary` -- and `git ls-files --eol` reports each file's endings in the index
    and in the working copy. A writer that opens a repo file in text mode on
    Windows, or an editor that saves one with CRLF, puts CRLF back; nothing else
    in this run would notice until the file was next staged and git rewrote it.
    """
    completed = subprocess.run(
        ["git", "ls-files", "--eol"], cwd=ROOT, capture_output=True, text=True, errors="replace"
    )
    if completed.returncode != 0:
        return 0, [], "git ls-files --eol exited %d: %s" % (
            completed.returncode, completed.stderr.strip()
        )

    checked, offenders = 0, []
    for line in completed.stdout.splitlines():
        if "\t" not in line:
            continue
        info, path = line.split("\t", 1)
        fields = info.split()
        if len(fields) < 2:
            continue
        # a picture or a font: git reports it `-text`, and its bytes are never
        # normalised, so CRLF inside it is not a subject line
        if fields[0] == "i/-text":
            continue
        checked += 1
        if fields[1] in ("w/crlf", "w/mixed"):
            offenders.append("%s (%s)" % (path, fields[1]))
    return checked, offenders, ""


def detail(name, output):
    """A short count for the summary line, from whatever each suite prints."""
    if "worker unit tests" == name:
        match = re.search(r"pass (\d+)", output)
        return "%s tests" % match.group(1) if match else ""
    if "local D1 harness" == name:
        checks = len(re.findall(r"^  ok    ", output, re.MULTILINE))
        return "%d checks" % checks
    match = re.search(r"Ran (\d+) tests", output)
    return "%s tests" % match.group(1) if match else ""


def main():
    if not shutil.which("node"):
        print("node is not installed; the Worker suites need it")
        return 1

    started = time.time()
    interactive = sys.stdout.isatty()

    # before the suites: it costs one git call, and a file that has drifted back
    # to CRLF is worth saying before a two-minute run
    checked, offenders, error = line_endings()
    if error:
        print("  FAIL  %-20s %s" % ("line endings", error))
        return 1
    if offenders:
        print("  FAIL  %-20s %d tracked text file(s) hold CRLF in the working tree" % (
            "line endings", len(offenders)))
        for line in offenders[:20]:
            print("   ", line)
        if len(offenders) > 20:
            print("    ... and %d more" % (len(offenders) - 20))
        print("\n  write repo files with newline=\"\\n\"; git rewrites CRLF on every staging")
        return 1
    print("  ok    %-20s %-10s" % ("line endings", "%d files" % checked), flush=True)

    for name, command in SUITES:
        if interactive:
            print("%-24s ..." % name, end="", flush=True)
        began = time.time()
        completed = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, errors="replace"
        )
        took = time.time() - began
        output = completed.stdout + completed.stderr

        if completed.returncode != 0:
            print("%s  FAIL  %-20s %5.1fs" % ("\r" if interactive else "", name, took))
            print()
            print("\n".join(output.rstrip().splitlines()[-45:]))
            print("\nstopped: %s exited %d" % (name, completed.returncode))
            return completed.returncode

        count = detail(name, output)
        print("%s  ok    %-20s %-10s %5.1fs" % ("\r" if interactive else "", name, count, took), flush=True)

    print("\nall %d checks passed in %.1fs" % (len(SUITES) + 1, time.time() - started))
    return 0


if __name__ == "__main__":
    sys.exit(main())
