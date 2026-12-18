"""Prove that the rebuild check can fail: a moved via in the board it compares with.

    tools/kipython tools/selftest-reproduce.py <board> <net>

Copies the committed board to a temporary directory, moves the via of <net> nearest to the
board origin by 0.5 mm in x on the copy and runs `tools/reproduce.py <board> --committed <copy>`.
That rebuilds the board from its sources in a copy of the working tree, as the real check does,
and must report the via at both positions under <net>. The committed board is not touched.
"""
import os
import shutil
import subprocess
import sys
import tempfile

import pcbnew

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHIFT = 0.5  # mm


def main(name, net):
    # Outside the repository, as tools/reproduce.py requires for its copy.
    out = tempfile.mkdtemp(prefix="selftest-reproduce-%s-" % name)
    try:
        path = os.path.join(out, name + ".kicad_pcb")
        shutil.copy(os.path.join(REPO, "boards", name, "eda", name + ".kicad_pcb"), path)
        board = pcbnew.LoadBoard(path)
        origin = board.GetDesignSettings().GetAuxOrigin()
        vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
        if not vias:
            print("selftest: %s: no via on net %s to move" % (name, net))
            return 1
        via = min(vias, key=lambda v: (v.GetPosition().x, v.GetPosition().y))
        pos = via.GetPosition()
        via.SetPosition(pcbnew.VECTOR2I(pos.x + pcbnew.FromMM(SHIFT), pos.y))
        pcbnew.SaveBoard(path, board)
        x, y = pcbnew.ToMM(pos.x - origin.x), pcbnew.ToMM(pos.y - origin.y)
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        r = subprocess.run([os.path.join(REPO, "tools", "kipython"), os.path.join(REPO, "tools", "reproduce.py"), name,
                            "--committed", path, "--work", os.path.join(out, "work")],
                           cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        moved = "via at (%.3f, %.3f)" % (x + SHIFT, y)
        rebuilt = "via at (%.3f, %.3f)" % (x, y)
        lines = r.stdout.splitlines()
        ok = (r.returncode == 1 and any(l.startswith("  %s (" % net) for l in lines)
              and any("committed:" in l and moved in l for l in lines) and any("rebuilt:" in l and rebuilt in l for l in lines))
        if ok:
            print("selftest: %s: a %s via moved by %.1f mm to (%.3f, %.3f) is reported by the rebuild check, as expected" % (name, net, SHIFT, x + SHIFT, y))
            return 0
        print("selftest: %s: a %s via moved by %.1f mm to (%.3f, %.3f) was NOT reported by the rebuild check:\n%s" % (
            name, net, SHIFT, x + SHIFT, y, "\n".join(l for l in lines if "Debug:" not in l and "memory leak" not in l and "wxApp" not in l)))
        return 1
    finally:
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
