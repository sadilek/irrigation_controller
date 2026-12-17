"""Run only the checks affected by changes on the current branch and working tree.

    python3 tools/verify-changes.py [--base REF]

Always runs the private-data hygiene check (CLAUDE.md). Then inspects changed files:
  * docs / metadata only (docs/, README.md, CLAUDE.md, LICENSES/, .gitignore, *.md):
      no hardware, enclosure or firmware checks needed.
  * boards/<board>/...:
      runs `make verify BOARD=<board>` and that board's selftest.
  * firmware/valve-node/...:
      runs `make firmware-test` and the firmware selftest.
  * tools/, lib/, scripts/, Makefile, pyproject.toml, uv.lock, pcb.toml, .obeya/,
    or any unclassified path (or if the base branch cannot be determined):
      runs the full suite (verify on all boards + full selftest + firmware-test).
"""
import argparse
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ALL_BOARDS = ("throwaway", "valve-node", "controller")
DOC_FILES = {"README.md", "CLAUDE.md", ".gitignore"}
DOC_PREFIXES = ("docs/", "LICENSES/")
GLOBAL_FILES = {"Makefile", "pyproject.toml", "uv.lock", "pcb.toml"}
GLOBAL_PREFIXES = ("tools/", "lib/", "scripts/", ".obeya/")


def git(*args):
    return subprocess.run(["git", *args], cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def check_private_data():
    # Split literals so this script does not trigger CLAUDE.md's own private-data grep.
    patterns = ("/" + "Users/", "192" + r"\.168", "@" + "gmail")
    r = git("grep", "-n", "-I", "-e", patterns[0], "-e", patterns[1], "-e", patterns[2])
    if r.returncode == 1:
        return True
    if r.returncode != 0:
        print(f"verify-changes: git grep failed: {r.stderr}", file=sys.stderr)
        return False
    bad = [line for line in r.stdout.splitlines() if not line.startswith("CLAUDE.md:")]
    if bad:
        print("verify-changes: private data match found:\n" + "\n".join(bad), file=sys.stderr)
        return False
    return True


def detect_changes(base_ref):
    base = None
    for ref in ([base_ref] if base_ref else ["origin/main", "main"]):
        r = git("merge-base", "HEAD", ref)
        if r.returncode == 0 and r.stdout.strip():
            base = r.stdout.strip()
            break
    if base is None:
        return None
    files = set()
    for args in (
        ("diff", "--name-only", f"{base}...HEAD"),
        ("diff", "--name-only"),
        ("diff", "--cached", "--name-only"),
        ("ls-files", "--others", "--exclude-standard"),
    ):
        r = git(*args)
        if r.returncode == 0:
            files.update(line.strip() for line in r.stdout.splitlines() if line.strip())
    return sorted(files)


def classify(files):
    if files is None:
        return set(ALL_BOARDS), True, "base branch unknown"
    if not files:
        return set(), False, "no changed files"
    boards = set()
    firmware = False
    for path in files:
        if path in DOC_FILES or any(path.startswith(p) for p in DOC_PREFIXES):
            continue
        if path in GLOBAL_FILES or any(path.startswith(p) for p in GLOBAL_PREFIXES):
            return set(ALL_BOARDS), True, f"shared file changed ({path})"
        if path.startswith("boards/"):
            parts = path.split("/")
            if len(parts) >= 2 and parts[1] in ALL_BOARDS:
                boards.add(parts[1])
                continue
        if path.startswith("firmware/"):
            firmware = True
            continue
        return set(ALL_BOARDS), True, f"unclassified file changed ({path})"
    return boards, firmware, f"{len(files)} changed file(s)"


def run_step(label, cmd):
    t0 = time.monotonic()
    r = subprocess.run(cmd, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return label, r.returncode, time.monotonic() - t0, r.stdout


def main():
    parser = argparse.ArgumentParser(description="Run checks scoped to changed files.")
    parser.add_argument("--base", help="base git ref to diff against (default: origin/main or main)")
    args = parser.parse_args()

    t0 = time.monotonic()
    if not check_private_data():
        return 1

    files = detect_changes(args.base)
    boards, firmware, reason = classify(files)
    if not boards and not firmware:
        print(f"verify-changes: docs/metadata only ({reason}); private-data check passed in {time.monotonic() - t0:.2f}s")
        return 0

    ordered_boards = [b for b in ALL_BOARDS if b in boards]
    scopes = list(ordered_boards) + (["firmware"] if firmware else [])
    print(f"verify-changes: checking {', '.join(scopes)} ({reason})")

    # Run per-board verify and firmware-test in parallel (each writes only to its own build/<board>/).
    jobs = [(f"verify {b}", ["make", "--no-print-directory", "verify", f"BOARD={b}"]) for b in ordered_boards]
    if firmware:
        jobs.append(("firmware-test", ["make", "--no-print-directory", "firmware-test"]))

    failed = False
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        futs = [ex.submit(run_step, label, cmd) for label, cmd in jobs]
        for fut in as_completed(futs):
            label, rc, dt, out = fut.result()
            status = "OK" if rc == 0 else f"FAILED (exit {rc})"
            print(f"verify-changes: {label}: {status} ({dt:.1f}s)")
            if rc != 0:
                print(out)
                failed = True
    if failed:
        return 1

    # Then run the matching selftest scopes (itself parallel across all negative cases).
    label, rc, dt, out = run_step("selftest", ["python3", "tools/selftest.py", "--only", ",".join(scopes)])
    print(out.rstrip())
    if rc != 0:
        return 1
    print(f"verify-changes: all checks passed in {time.monotonic() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
