#!/usr/bin/env python3
"""Run the suites this project has, in one go, stopping at the first failure.

    python tools/check_all.py

The storefront's Worker, its database harness and the refresh tools are gone, and
the suites that covered them went with them. What is left is the creator row: the
page reads it as a deck of cards, and these four suites check that every card
agrees with itself, that the picture refresh finds each card, that the lookup
prints a card in the page's own markup, and that the status watcher and the
preview server still behave.

A suite whose file is missing is skipped with a note rather than failing the run,
so this file stays correct while a tool is away and picks it straight back up when
it returns. The line-ending check comes first: it reads the repo rather than the
code, and a writer that opens a file in text mode on Windows puts CRLF back.
"""

import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# cheapest first; each entry is a suite file in this folder
SUITES = [
    ("creator cards", "test_creator_cards.py"),
    ("creator lookup", "test_creator_lookup.py"),
    ("creator refresh", "test_refresh_creators.py"),
    ("status watcher", "test_track_status.py"),
]


def line_endings():
    """(checked, offenders, error) for the tracked text files, from git itself.

    `.gitattributes` marks the pictures and fonts `binary`, and `git ls-files
    --eol` reports each file's endings in the index and in the working copy, so
    a file that has drifted back to CRLF is caught before it is staged.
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
        if len(fields) < 2 or fields[0] == "i/-text":
            continue
        checked += 1
        if fields[1] in ("w/crlf", "w/mixed"):
            offenders.append("%s (%s)" % (path, fields[1]))
    return checked, offenders, ""


def count(output):
    """The test count a suite reports, for the summary line."""
    match = re.search(r"Ran (\d+) tests", output)
    return "%s tests" % match.group(1) if match else ""


def main():
    started = time.time()

    checked, offenders, error = line_endings()
    if error:
        print("  FAIL  %-18s %s" % ("line endings", error))
        return 1
    if offenders:
        print("  FAIL  %-18s %d tracked text file(s) hold CRLF" % ("line endings", len(offenders)))
        for line in offenders[:20]:
            print("   ", line)
        print('\n  write repo files with newline="\\n"; git rewrites CRLF on every staging')
        return 1
    print("  ok    %-18s %-9s" % ("line endings", "%d files" % checked), flush=True)

    ran = 0
    for name, filename in SUITES:
        path = os.path.join(ROOT, "tools", filename)
        if not os.path.exists(path):
            print("  skip  %-18s %s is not here" % (name, filename), flush=True)
            continue

        began = time.time()
        completed = subprocess.run(
            [sys.executable, path], cwd=ROOT, capture_output=True, text=True, errors="replace"
        )
        took = time.time() - began
        output = completed.stdout + completed.stderr
        ran += 1

        if completed.returncode != 0:
            print("  FAIL  %-18s %5.1fs" % (name, took))
            print()
            print("\n".join(output.rstrip().splitlines()[-40:]))
            print("\nstopped: %s exited %d" % (name, completed.returncode))
            return completed.returncode

        print("  ok    %-18s %-9s %5.1fs" % (name, count(output), took), flush=True)

    print("\n%d suite(s) and the line endings passed in %.1fs" % (ran, time.time() - started))
    return 0


if __name__ == "__main__":
    sys.exit(main())
