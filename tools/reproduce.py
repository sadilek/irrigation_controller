"""Prove that the sources give the committed board: rebuild it in a copy and compare the content.

    tools/kipython tools/reproduce.py <board> [--committed FILE] [--work DIR]
    tools/kipython tools/reproduce.py --compare <expected.kicad_pcb> <actual.kicad_pcb>

The first form copies the working tree (every file git tracks or would track, so uncommitted
changes count) to a directory outside the repository (<tmp>/reproduce-<id>/<board>/, or
--work DIR; Zener reads every pcb.toml below the repository and a copied one breaks it), deletes the board file there and runs
`make apply layout drc` in the copy, as `make all` does on a fresh clone. Then it compares the
rebuilt board with boards/<board>/eda/<board>.kicad_pcb (or with --committed FILE). The board in
boards/ is only read: nothing here writes into the repository, and the script fails if a file
git tracks in boards/<board>/eda/ changed while it ran. The ordered valve node must never be overwritten by a
rebuild.

The second form compares two board files and nothing else.

Compared through pcbnew, in board units (nanometres), exactly: footprints (reference, footprint,
value, position, rotation, side), pads (number, position, net, shape, size, drill, layers),
tracks and arcs (net, layer, ends, width), vias (net, position, diameter, drill, layers), zones
and rule areas (net, layers, outline, priority) and the filled area of every zone per layer
(to 0.001 mm^2), and the board outline. UUIDs, the order of items in the file and anything
in Gerber files do not count. A difference is printed per net with coordinates in millimetres
from the board's origin (as in layout.py), and the exit status is 1.

Freerouting does not give the same tracks twice, so a board routed by it (the throwaway board)
cannot be checked this way (docs/toolchain.md, "What does not hold up", 10).
"""
import argparse
import collections
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

import pcbnew

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AREA_TOLERANCE = 1e-3  # mm^2
MAX_LINES_PER_NET = 20

NM = 1e6


def _mm(v):
    return v / NM


class Snapshot:
    """The content of one board file as multisets of plain tuples, grouped by net."""

    def __init__(self, path):
        self.path = path
        self.board = pcbnew.LoadBoard(path)
        aux = self.board.GetDesignSettings().GetAuxOrigin()
        self.origin = (aux.x, aux.y)
        self.items = collections.defaultdict(collections.Counter)  # group -> Counter of item tuples
        self.areas = {}  # zone key -> {layer name: filled area in mm^2}
        b = self.board
        layer = b.GetLayerName
        for fp in b.GetFootprints():
            pos = fp.GetPosition()
            self.items["(footprints)"][("footprint", fp.GetReference(), fp.GetFPIDAsString(), fp.GetValue(),
                                         self._pt(pos), round(fp.GetOrientationDegrees(), 3), layer(fp.GetLayer()))] += 1
            for p in fp.Pads():
                lset = tuple(layer(l) for l in p.GetLayerSet().Seq())
                size = p.GetSize(pcbnew.F_Cu)
                drill = p.GetDrillSize()
                self.items[p.GetNetname() or "(no net)"][("pad", fp.GetReference(), p.GetNumber(), self._pt(p.GetPosition()),
                                                          p.GetShape(), (size.x, size.y), (drill.x, drill.y), lset,
                                                          round(p.GetOrientationDegrees(), 3))] += 1
        for t in b.GetTracks():
            net = t.GetNetname() or "(no net)"
            cls = t.GetClass()
            if cls == "PCB_VIA":
                lset = tuple(layer(l) for l in t.GetLayerSet().Seq())
                self.items[net][("via", self._pt(t.GetPosition()), t.GetWidth(pcbnew.F_Cu), t.GetDrillValue(), lset)] += 1
            else:
                a, e = sorted([self._pt(t.GetStart()), self._pt(t.GetEnd())])
                mid = (self._pt(t.GetMid()),) if cls == "PCB_ARC" else ()
                kind = "arc" if cls == "PCB_ARC" else "track"
                self.items[net][(kind, layer(t.GetLayer()), a, e) + mid + (t.GetWidth(),)] += 1
        for z in b.Zones():
            net = z.GetNetname() or "(no net)"
            layers = tuple(layer(l) for l in z.GetLayerSet().Seq())
            outline = []
            poly = z.Outline()
            for i in range(poly.OutlineCount()):
                ring = [self._pt(poly.COutline(i).CPoint(j)) for j in range(poly.COutline(i).PointCount())]
                outline.append(self._canonical_ring(ring))
            kind = "rule area" if z.GetIsRuleArea() else "zone"
            key = (kind, layers, tuple(outline), z.GetAssignedPriority(), z.GetZoneName())
            self.items[net][key] += 1
            if not z.GetIsRuleArea():
                self.areas.setdefault((net,) + key, []).append(
                    {layer(l): z.GetFilledPolysList(l).Area() / NM / NM for l in z.GetLayerSet().Seq()})
        for d in b.GetDrawings():
            if d.GetLayer() == pcbnew.Edge_Cuts and d.GetClass() == "PCB_SHAPE":
                pts = sorted([self._pt(d.GetStart()), self._pt(d.GetEnd())])
                self.items["(board outline)"][("edge", d.GetShapeStr(), tuple(pts), self._pt(d.GetCenter()))] += 1

    def _pt(self, v):
        return (v.x - self.origin[0], v.y - self.origin[1])

    @staticmethod
    def _canonical_ring(ring):
        if not ring:
            return ()
        i = ring.index(min(ring))
        return tuple(ring[i:] + ring[:i])


def _fmt_pt(p):
    return "(%.3f, %.3f)" % (_mm(p[0]), _mm(p[1]))


def points(item):
    """The coordinates an item is drawn at, for the region a net's differences lie in."""
    kind = item[0]
    if kind == "footprint":
        return [item[4]]
    if kind == "pad":
        return [item[3]]
    if kind == "via":
        return [item[1]]
    if kind in ("track", "arc"):
        return [item[2], item[3]]
    if kind in ("zone", "rule area"):
        return [p for ring in item[2] for p in ring]
    if kind == "edge":
        return list(item[2])
    return []


def describe(item):
    kind = item[0]
    if kind == "footprint":
        _, ref, fpid, value, pos, rot, side = item
        return "footprint %s %s (%s) at %s, %g deg, %s" % (ref, fpid, value, _fmt_pt(pos), rot, side)
    if kind == "pad":
        _, ref, num, pos, shape, size, drill, layers, rot = item
        return "pad %s.%s at %s, size %.3f x %.3f%s, %g deg" % (
            ref, num, _fmt_pt(pos), _mm(size[0]), _mm(size[1]), ", drill %.3f" % _mm(drill[0]) if drill[0] else "", rot)
    if kind == "via":
        _, pos, dia, drill, layers = item
        return "via at %s, %.3f/%.3f mm, %s" % (_fmt_pt(pos), _mm(dia), _mm(drill), "-".join(layers))
    if kind in ("track", "arc"):
        layer, a, e = item[1:4]
        width = item[-1]
        via = " through %s" % _fmt_pt(item[4]) if kind == "arc" else ""
        return "%s %s %s-%s%s, %.3f mm" % (kind, layer, _fmt_pt(a), _fmt_pt(e), via, _mm(width))
    if kind in ("zone", "rule area"):
        _, layers, outline, prio, name = item
        first = outline[0] if outline and outline[0] else ()
        return "%s%s on %s, %d corners from %s, priority %d" % (
            kind, " '%s'" % name if name else "", ",".join(layers), sum(len(r) for r in outline),
            _fmt_pt(first[0]) if first else "?", prio)
    if kind == "edge":
        _, shape, pts, centre = item
        return "outline %s %s-%s" % (shape, _fmt_pt(pts[0]), _fmt_pt(pts[1]))
    return repr(item)


def compare(expected_path, actual_path, label_expected="committed", label_actual="rebuilt"):
    """Print every difference between two boards, grouped by net. Returns the number of differences."""
    exp, act = Snapshot(expected_path), Snapshot(actual_path)
    diffs = collections.defaultdict(list)
    where = collections.defaultdict(list)
    for group in sorted(set(exp.items) | set(act.items)):
        only_exp = exp.items[group] - act.items[group]
        only_act = act.items[group] - exp.items[group]
        for item in sorted(only_exp.elements(), key=repr):
            diffs[group].append("only %-10s %s" % (label_expected + ":", describe(item)))
            where[group] += points(item)
        for item in sorted(only_act.elements(), key=repr):
            diffs[group].append("only %-10s %s" % (label_actual + ":", describe(item)))
            where[group] += points(item)
    for key in sorted(set(exp.areas) & set(act.areas), key=repr):
        a, b = exp.areas[key], act.areas[key]
        if len(a) != len(b):
            continue  # a different count of equal zones is reported above
        for fa, fb in zip(sorted(a, key=repr), sorted(b, key=repr)):
            for lay in sorted(set(fa) | set(fb)):
                va, vb = fa.get(lay, 0.0), fb.get(lay, 0.0)
                if abs(va - vb) > AREA_TOLERANCE:
                    diffs[key[0]].append("filled area on %s: %.3f mm^2 %s, %.3f mm^2 %s (%s)" % (
                        lay, va, label_expected, vb, label_actual, describe(key[1:])))
                    where[key[0]] += points(key[1:])
    total = sum(len(v) for v in diffs.values())
    if total:
        print("reproduce: %d difference(s) in %d net(s) or group(s): %s" % (total, len(diffs), ", ".join(sorted(diffs))))
        for group in sorted(diffs):
            lines = diffs[group]
            pts = where[group]
            region = ""
            if pts:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                region = ", between %s and %s" % (_fmt_pt((min(xs), min(ys))), _fmt_pt((max(xs), max(ys))))
            print("  %s (%d difference%s%s):" % (group, len(lines), "" if len(lines) == 1 else "s", region))
            for line in lines[:MAX_LINES_PER_NET]:
                print("    " + line)
            if len(lines) > MAX_LINES_PER_NET:
                print("    ... and %d more" % (len(lines) - MAX_LINES_PER_NET))
        print("  (coordinates in mm from the board origin, as in layout.py)")
    else:
        counts = collections.Counter(item[0] for c in exp.items.values() for item in c.elements())
        print("reproduce: same content: %s" % ", ".join("%d %ss" % (n, k) for k, n in sorted(counts.items())))
    return total


def _digest(directory):
    """Hashes of the files git tracks in a directory (KiCad's own .kicad_prl, written by any DRC run, is ignored)."""
    names = subprocess.run(["git", "ls-files", "-z", "--", directory], cwd=REPO, stdout=subprocess.PIPE,
                           check=True).stdout.decode().split("\0")
    h = {}
    for rel in sorted(n for n in names if n):
        p = os.path.join(REPO, rel)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h[rel] = hashlib.sha256(f.read()).hexdigest()
        else:
            h[rel] = None
    return h


def default_work(board):
    """Outside the repository: Zener reads every pcb.toml below the workspace root, and a copied one breaks it."""
    tag = hashlib.sha256(REPO.encode()).hexdigest()[:8]
    return os.path.join(tempfile.gettempdir(), "reproduce-%s" % tag, board)


def rebuild(board, work):
    """Copy the working tree into <work>/src and rebuild the board there. Returns the rebuilt board's path."""
    src = os.path.join(work, "src")
    if os.path.exists(work):
        shutil.rmtree(work)
    os.makedirs(src)
    files = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO,
                           stdout=subprocess.PIPE, check=True).stdout.decode().split("\0")
    for rel in files:
        if not rel or not os.path.isfile(os.path.join(REPO, rel)):
            continue  # deleted in the working tree
        dest = os.path.join(src, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.join(REPO, rel), dest)
    for tool_dir in (".tools", ".venv"):  # installed by `make setup`, too large to copy
        os.symlink(os.path.join(REPO, tool_dir), os.path.join(src, tool_dir))
    pcb = os.path.join(src, "boards", board, "eda", board + ".kicad_pcb")
    if not os.path.exists(pcb):
        sys.exit("reproduce: boards/%s/eda/%s.kicad_pcb is not in git" % (board, board))
    os.remove(pcb)  # from scratch, as on a fresh clone: Zener keeps footprints already on a board
    log = os.path.join(work, "rebuild.log")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}  # the copy's tools/, not this one's
    with open(log, "w") as f:
        for target in ("apply", "layout", "drc"):
            r = subprocess.run(["make", "--no-print-directory", target, "BOARD=" + board], cwd=src, env=env,
                               stdout=f, stderr=subprocess.STDOUT)
            if r.returncode != 0 and target != "drc":
                sys.exit("reproduce: `make %s BOARD=%s` failed in the copy, see %s" % (target, board, log))
            if r.returncode != 0:
                # The rebuilt board is saved even with violations; `make verify` reports them on the real one.
                print("reproduce: the rebuilt board has DRC violations, see %s" % log)
    return pcb


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("board", nargs="?")
    ap.add_argument("--committed", help="board file to compare the rebuild with (default: boards/<board>/eda/<board>.kicad_pcb)")
    ap.add_argument("--work", help="directory for the copy, outside the repository (default: <tmp>/reproduce-<id>/<board>/)")
    ap.add_argument("--compare", nargs=2, metavar=("EXPECTED", "ACTUAL"), help="only compare two board files")
    args = ap.parse_args()
    if args.compare:
        return 1 if compare(*args.compare, label_expected="expected", label_actual="actual") else 0
    if not args.board:
        ap.error("name a board or use --compare")
    board = args.board
    with open(os.path.join(REPO, "boards", board, "layout.py")) as f:
        if ".autoroute(" in f.read():
            print("reproduce: %s is routed by Freerouting, which gives different tracks on every run; it cannot be checked" % board)
            return 1
    work = os.path.abspath(args.work) if args.work else default_work(board)
    if os.path.commonpath([work, REPO]) == REPO:
        sys.exit("reproduce: the copy has to lie outside the repository: %s" % work)
    eda = os.path.join(REPO, "boards", board, "eda")
    committed = os.path.abspath(args.committed) if args.committed else os.path.join(eda, board + ".kicad_pcb")
    before = _digest(eda)
    t0 = time.monotonic()
    rebuilt = rebuild(board, work)
    print("reproduce: %s rebuilt in a copy in %.0f s (%s)" % (board, time.monotonic() - t0, work))
    n = compare(committed, rebuilt)
    if _digest(eda) != before:
        print("reproduce: boards/%s/eda/ changed while the check ran; restore it with `git checkout -- boards/%s/eda/`" % (board, board))
        return 2
    if n:
        print("reproduce: %s: the sources do NOT give the committed board" % board)
        return 1
    print("reproduce: %s: the sources give the committed board" % board)
    return 0


if __name__ == "__main__":
    sys.exit(main())
