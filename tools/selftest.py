"""Run all negative self-tests in parallel in isolated directories.

    python3 tools/selftest.py [--only throwaway,valve-node,controller,firmware] [--pcb CMD]

Every check proves that a real check can fail when a defect is introduced:
  * throwaway:  lowered lid collides with header
  * valve-node: lowered lid, shifted UPDI plug, board support without pin pockets,
                coarse thread loft (8 steps/turn), changed schematic net label,
                3 DRC rules (24 VAC to logic, no copper under optocouplers, screw heads),
                a moved via that the rebuild check must report
  * controller: lowered lid, board support without pin pockets, missing stand-in,
                lid hooks too long to tip open,
                4 DRC rules (24 VAC to logic, inside 24 VAC side, isolation gap, screw heads),
                a moved via that the rebuild check must report
  * firmware:   simulator with wrong bus-loss timeout fails bustest;
                controller supervisor that ignores the other valves fails its tests

Each enclosure/collision test writes into its own temporary directory under build/<board>/selftest/
so it never overwrites build/<board>/enclosure/ and all tests can run concurrently.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
KIPY = str(REPO / "tools" / "kipython")
PCB_DEFAULT = f"{REPO / '.tools' / 'bin' / 'pcb'} +0.4.101"


def run_cmd(cmd, cwd=REPO):
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return r.returncode, r.stdout


def ensure_fab(boards):
    """Ensure build/<board>/fab/<board>.step and the placement file exist for collision selftests."""
    fab = lambda b: REPO / "build" / b / "fab"
    missing = [b for b in boards if not ((fab(b) / f"{b}.step").exists() and (fab(b) / f"{b}-cpl-jlcpcb.csv").exists())]
    if not missing:
        return
    with ThreadPoolExecutor(max_workers=len(missing)) as ex:
        futs = {ex.submit(run_cmd, ["make", "--no-print-directory", "fab", f"BOARD={b}"]): b for b in missing}
        for fut in as_completed(futs):
            b = futs[fut]
            rc, out = fut.result()
            if rc != 0:
                sys.exit(f"selftest: `make fab BOARD={b}` failed:\n{out}")


def warm_thread_cache():
    cache_dir = REPO / "build" / ".cache" / "threads"
    if cache_dir.exists() and len(list(cache_dir.glob("*.brep"))) >= 2:
        return
    code = (
        "import sys; sys.path.insert(0, 'tools'); import printthread; "
        "printthread.external_thread(26.4, 16.5); printthread.internal_thread(26.4, 12.0, 33.0)"
    )
    rc, out = run_cmd(["uv", "run", "python", "-c", code])
    if rc != 0:
        sys.exit(f"selftest: warming thread cache failed:\n{out}")


def test_enclosure_collide(board, enc_args, label):
    parent = REPO / "build" / board / "selftest"
    parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="enc-", dir=parent))
    try:
        cmd = ["uv", "run", "python", f"boards/{board}/enclosure.py", "--no-views", "--no-stl", "--out", str(tmp), *enc_args]
        rc, out = run_cmd(cmd)
        if rc != 0:
            return False, f"selftest: {label}: enclosure script failed unexpectedly:\n{out}"
        rc, out = run_cmd(["uv", "run", "python", "tools/collide.py", board, "--enclosure-dir", str(tmp)])
        if rc == 0:
            return False, f"selftest: {label} NOT detected"
        return True, f"selftest: {label} detected as expected"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_enclosure_fails(board, enc_args, label):
    parent = REPO / "build" / board / "selftest"
    parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="enc-", dir=parent))
    try:
        cmd = ["uv", "run", "python", f"boards/{board}/enclosure.py", "--no-views", "--no-stl", "--out", str(tmp), *enc_args]
        rc, out = run_cmd(cmd)
        if rc == 0:
            return False, f"selftest: {label} NOT detected"
        return True, f"selftest: {label} detected as expected"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_controller_missing_standin():
    parent = REPO / "build" / "controller" / "selftest"
    parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="standin-", dir=parent))
    try:
        existing = REPO / "build" / "controller"
        if (existing / "enclosure" / "base.step").exists() and (existing / "stand-ins.step").exists():
            shutil.copytree(existing / "enclosure", tmp / "enclosure")
            for fn in ("plugs.step", "plugs-lid-open.step", "stand-ins.step"):
                if (existing / fn).exists():
                    shutil.copy2(existing / fn, tmp / fn)
        else:
            rc, out = run_cmd(["uv", "run", "python", "boards/controller/enclosure.py", "--no-views", "--no-stl", "--out", str(tmp)])
            if rc != 0:
                return False, f"selftest: controller stand-in setup failed:\n{out}"
        (tmp / "stand-ins.json").write_text('["J3"]\n')
        # Every populated part of the controller has a 3D model, so a part without one is added to a copy of
        # the placement file: a designator that is neither in the board STEP nor a stand-in.
        placement = existing / "fab" / "controller-cpl-jlcpcb.csv"
        rows = placement.read_text().splitlines()
        (tmp / "placement.csv").write_text("\n".join(rows + [",".join(["X99"] + rows[1].split(",")[1:])]) + "\n")
        rc, out = run_cmd(["uv", "run", "python", "tools/collide.py", "controller", "--enclosure-dir", str(tmp), "--placement", str(tmp / "placement.csv")])
        if rc == 0 or "populated parts without a 3D model, not checked" not in out:
            return False, f"selftest: populated part missing in the collision check NOT detected\n{out}"
        return True, "selftest: populated part missing in the collision check detected as expected"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_drc(board, net, layer, x1, y1, x2, y2, expected):
    rc, out = run_cmd([KIPY, "tools/selftest-drc.py", board, net, layer, x1, y1, x2, y2, expected])
    lines = [l for l in out.splitlines() if "memory leak" not in l and "create wxApp" not in l]
    msg = "\n".join(lines).strip()
    return rc == 0, msg


def test_reproduce(board, net):
    rc, out = run_cmd([KIPY, "tools/selftest-reproduce.py", board, net])
    lines = [l for l in out.splitlines() if "memory leak" not in l and "create wxApp" not in l and "Debug:" not in l]
    return rc == 0, "\n".join(lines).strip()


def test_schematic(board, pcb_cmd):
    rc, out = run_cmd(["tools/selftest-schematic.sh", board, *pcb_cmd.split()])
    return rc == 0, out.strip()


def test_firmware():
    rc, out = run_cmd(["make", "--no-print-directory", "-C", "firmware/valve-node", "selftest-sim"])
    if rc != 0:
        return False, f"selftest: building firmware selftest-sim failed:\n{out}"
    rc, out = run_cmd([
        "uv", "run", "python", "firmware/valve-node/bustest.py",
        "--simulator", "build/valve-node/firmware/sim-selftest",
        "--only", "sim_bus_loss",
    ])
    if rc == 0:
        return False, "selftest: wrong bus-loss timeout NOT detected"
    return True, "selftest: wrong bus-loss timeout detected as expected"


def test_controller_firmware():
    rc, out = run_cmd(["make", "--no-print-directory", "-C", "firmware/controller",
                       "../../build/controller/firmware/test-supervisor-selftest"])
    if rc != 0:
        return False, f"selftest: building the controller supervisor selftest failed:\n{out}"
    rc, out = run_cmd(["build/controller/firmware/test-supervisor-selftest"])
    if rc == 0:
        return False, "selftest: supervisor that ignores the other valves NOT detected"
    return True, "selftest: supervisor that ignores the other valves detected as expected"


def main():
    parser = argparse.ArgumentParser(description="Run project self-tests in parallel.")
    parser.add_argument("--only", help="comma-separated scopes: throwaway,valve-node,controller,firmware")
    parser.add_argument("--pcb", default=PCB_DEFAULT, help="Zener pcb command (with version pin)")
    args = parser.parse_args()

    all_scopes = {"throwaway", "valve-node", "controller", "firmware"}
    scopes = set(args.only.split(",")) if args.only else all_scopes
    unknown = scopes - all_scopes
    if unknown:
        sys.exit(f"selftest: unknown scope(s): {', '.join(sorted(unknown))}")

    t0 = time.monotonic()
    boards_needing_fab = [b for b in ("throwaway", "valve-node", "controller") if b in scopes]
    if boards_needing_fab:
        ensure_fab(boards_needing_fab)
    if "valve-node" in scopes:
        warm_thread_cache()

    tasks = []
    if "throwaway" in scopes:
        tasks.append(("throwaway:lid-drop", lambda: test_enclosure_collide("throwaway", ["--lid-drop", "6"], "collision")))

    if "valve-node" in scopes:
        tasks.extend([
            ("vn:lid-drop", lambda: test_enclosure_collide("valve-node", ["--lid-drop", "8"], "valve node collision")),
            ("vn:updi-shift", lambda: test_enclosure_collide("valve-node", ["--updi-shift", "1.27"], "UPDI plug between its pins")),
            ("vn:no-pockets", lambda: test_enclosure_collide("valve-node", ["--no-pockets"], "board support on the pins")),
            ("vn:thread-steps", lambda: test_enclosure_fails("valve-node", ["--thread-steps", "8"], "thread with too little play")),
            ("vn:schematic", lambda: test_schematic("valve-node", args.pcb)),
            ("vn:drc-ac", lambda: test_drc("valve-node", "GND", "F.Cu", "60.0", "31.0", "60.0", "33.0", "24 VAC to logic")),
            ("vn:drc-opto", lambda: test_drc("valve-node", "GND", "B.Cu", "62.0", "10.0", "66.0", "10.0", "no copper under the optocouplers")),
            ("vn:drc-screw", lambda: test_drc("valve-node", "GND", "F.Cu", "6.5", "2.0", "6.5", "6.0", "screw heads and standoffs")),
            ("vn:reproduce", lambda: test_reproduce("valve-node", "GND")),
        ])

    if "controller" in scopes:
        tasks.extend([
            ("ctrl:lid-drop", lambda: test_enclosure_collide("controller", ["--lid-drop", "4"], "controller collision")),
            ("ctrl:no-pockets", lambda: test_enclosure_collide("controller", ["--no-pockets"], "controller board support on the pins")),
            ("ctrl:standin", test_controller_missing_standin),
            ("ctrl:hook", lambda: test_enclosure_fails("controller", ["--hook", "2.5"], "lid that cannot be taken off")),
            ("ctrl:drc-ac", lambda: test_drc("controller", "GND", "F.Cu", "48.3", "52.0", "48.3", "54.0", "24 VAC to logic")),
            ("ctrl:drc-res", lambda: test_drc("controller", "RES_N", "F.Cu", "63.8", "24.0", "65.0", "24.0", "inside the 24 VAC side")),
            ("ctrl:drc-iso", lambda: test_drc("controller", "GND", "B.Cu", "48.0", "26.0", "50.0", "26.0", "no copper in the isolation gap")),
            ("ctrl:drc-screw", lambda: test_drc("controller", "GND", "F.Cu", "1.5", "24.0", "1.5", "28.0", "screw heads and standoffs")),
            ("ctrl:reproduce", lambda: test_reproduce("controller", "GND")),
        ])

    if "firmware" in scopes:
        tasks.append(("fw:bus-loss", test_firmware))
        tasks.append(("fw:interlock", test_controller_firmware))

    def run_timed(fn):
        ts = time.monotonic()
        ok, msg = fn()
        return ok, msg, time.monotonic() - ts

    workers = min(len(tasks), max(4, (os.cpu_count() or 4)))
    failed = False
    results = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(run_timed, fn): name for name, fn in tasks}
        for fut in as_completed(futs):
            name = futs[fut]
            results[name] = fut.result()

    for name, _ in tasks:
        ok, msg, dur = results[name]
        print(f"{msg} ({dur:.1f}s)")
        if not ok:
            failed = True

    dt = time.monotonic() - t0
    passed = sum(1 for ok, _, _ in results.values() if ok)
    print(f"selftest: {passed}/{len(tasks)} passed in {dt:.1f}s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
