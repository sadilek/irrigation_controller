"""Collision check: populated board (STEP from `make fab`) against every enclosure part.

    uv run python tools/collide.py <board>

Until a board has a layout there is no board STEP. If the enclosure script wrote
build/<board>/envelope.step (the board outline with its connectors as blocks, from mech.json), the
check runs against that and says so.

If the enclosure script wrote build/<board>/plugs.step (the mated plugs as blocks), those are
checked against the enclosure as well.

If it wrote build/<board>/plugs-lid-open.step (plugs that are plugged and pulled with the lid off,
such as a programming plug), those are checked against every enclosure part except the lid, and
against the board itself: such a plug stands among the board's parts.

If it wrote build/<board>/stand-ins.step, those blocks stand for populated parts that have no 3D model and
are missing in the board STEP; stand-ins.json names them. The check then fails if a part of the placement
file is in neither. Without stand-ins it names the missing parts and goes on.

Reports the overlapping volume per enclosure part and per board solid, and exits 1 if any overlap
exceeds the tolerance. Faces that merely touch (board resting on its standoffs) have zero volume
and pass. It does not check clearances: a part 0.05 mm from a wall passes.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np
from build123d import Compound, import_step
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.TopAbs import TopAbs_IN, TopAbs_ON, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

TOLERANCE_MM3 = 0.01
REPO = Path(__file__).resolve().parents[1]


def _bbox(shape_wrapped):
    """Axis-aligned bounding box (xmin, ymin, zmin, xmax, ymax, zmax) via BRepBndLib."""
    b = Bnd_Box()
    BRepBndLib.Add_s(shape_wrapped, b, False)
    c0, c1 = b.CornerMin(), b.CornerMax()
    return (c0.X(), c0.Y(), c0.Z(), c1.X(), c1.Y(), c1.Z())


def solid_bboxes(solids):
    """Precompute an (N, 6) array of bounding boxes for `solids`."""
    if not solids:
        return np.empty((0, 6), dtype=float)
    return np.array([_bbox(s.wrapped) for s in solids], dtype=float)


def _first_point(shape_wrapped):
    exp = TopExp_Explorer(shape_wrapped, TopAbs_VERTEX)
    if exp.More():
        return BRep_Tool.Pnt_s(TopoDS.Vertex(exp.Current()))
    return None


def _candidates(solids, sbbs, part):
    """Indices of solids that can possibly intersect `part`: exact face-bbox + containment filter."""
    if len(solids) == 0:
        return []
    pbb = _bbox(part.wrapped)
    hit_pbb = (
        (sbbs[:, 3] >= pbb[0]) & (sbbs[:, 0] <= pbb[3]) &
        (sbbs[:, 4] >= pbb[1]) & (sbbs[:, 1] <= pbb[4]) &
        (sbbs[:, 5] >= pbb[2]) & (sbbs[:, 2] <= pbb[5])
    )
    idxs = np.nonzero(hit_pbb)[0]
    if len(idxs) == 0:
        return []
    faces = part.faces()
    if not faces:
        return [int(i) for i in idxs]
    fbbs = np.array([_bbox(f.wrapped) for f in faces], dtype=float)
    s = sbbs[idxs]
    ov = (
        (s[:, None, 3] >= fbbs[None, :, 0]) & (s[:, None, 0] <= fbbs[None, :, 3]) &
        (s[:, None, 4] >= fbbs[None, :, 1]) & (s[:, None, 1] <= fbbs[None, :, 4]) &
        (s[:, None, 5] >= fbbs[None, :, 2]) & (s[:, None, 2] <= fbbs[None, :, 5])
    ).any(axis=1)
    cands = []
    part_solids = None
    classifiers = None
    for k, i in enumerate(idxs):
        i = int(i)
        if ov[k]:
            cands.append(i)
            continue
        # No boundary boxes overlap: can only intersect if one solid strictly contains the other.
        if part_solids is None:
            part_solids = part.solids()
            classifiers = [BRepClass3d_SolidClassifier(ps.wrapped) for ps in part_solids]
        pt = _first_point(solids[i].wrapped)
        contained = False
        if pt is not None:
            for cl in classifiers:
                cl.Perform(pt, 1e-5)
                if cl.State() in (TopAbs_IN, TopAbs_ON):
                    contained = True
                    break
        if not contained:
            # Check reverse containment only if solid's bbox encloses part's bbox.
            sb = sbbs[i]
            if sb[0] <= pbb[0] and sb[1] <= pbb[1] and sb[2] <= pbb[2] and sb[3] >= pbb[3] and sb[4] >= pbb[4] and sb[5] >= pbb[5]:
                scl = BRepClass3d_SolidClassifier(solids[i].wrapped)
                for ps in part_solids:
                    ppt = _first_point(ps.wrapped)
                    if ppt is not None:
                        scl.Perform(ppt, 1e-5)
                        if scl.State() in (TopAbs_IN, TopAbs_ON):
                            contained = True
                            break
        if contained:
            cands.append(i)
    return cands


def overlaps(solids, part, sbbs=None):
    """(volume, index, centre) for each solid that overlaps `part` by more than the tolerance."""
    if not solids:
        return []
    if sbbs is None:
        sbbs = solid_bboxes(solids)
    cands = _candidates(solids, sbbs, part)
    if not cands:
        return []
    # Check all candidates in one boolean call first; only drill down when an overlap exists.
    if len(cands) > 1:
        common = Compound([solids[i] for i in cands]).intersect(part)
        total = sum(s.volume for s in common.solids()) if common is not None else 0.0
        if total <= TOLERANCE_MM3:
            return []
    hits = []
    for i in cands:
        common = solids[i].intersect(part)
        volume = sum(s.volume for s in common.solids()) if common is not None else 0.0
        if volume > TOLERANCE_MM3:
            hits.append((volume, i, solids[i].bounding_box().center()))
    return hits


def report(name, hits, what):
    if not hits:
        print(f"collide: {name}: clear")
        return False
    total = sum(h[0] for h in hits)
    print(f"collide: {name}: COLLISION, {total:.2f} mm3 with {len(hits)} {what}")
    for volume, i, c in sorted(hits, key=lambda h: h[0], reverse=True)[:10]:
        print(f"           solid {i} at ({c.X:.1f}, {c.Y:.1f}, {c.Z:.1f}): {volume:.2f} mm3")
    return True


def main(name: str, enclosure_dir: Path = None, placement: Path = None) -> int:
    build = REPO / "build" / name
    enc_root = enclosure_dir if enclosure_dir is not None else build
    board_step = build / "fab" / f"{name}.step"
    parts = sorted((enc_root / "enclosure").glob("*.step"))
    if not board_step.exists() and (enc_root / "envelope.step").exists():
        board_step = enc_root / "envelope.step"
        print(f"collide: no board STEP yet, checking against the envelope from mech.json ({board_step.relative_to(REPO)})")
    if not board_step.exists() or not parts:
        sys.exit(f"collide: need {board_step.relative_to(REPO)} and {enc_root}/enclosure/*.step (run `make fab enclosure`)")

    board = import_step(str(board_step))
    board_solids = board.solids()
    solids = list(board_solids)
    bb = board.bounding_box()
    print(f"collide: board {len(solids)} solids, x {bb.min.X:.1f}..{bb.max.X:.1f}, y {bb.min.Y:.1f}..{bb.max.Y:.1f}, z {bb.min.Z:.1f}..{bb.max.Z:.1f} mm")
    plugs_step = enc_root / "plugs.step"
    if plugs_step.exists():  # mated plugs, written by the enclosure script: not on the board, but in the box
        plugs = import_step(str(plugs_step)).solids()
        solids += list(plugs)
        print(f"collide: plus {len(plugs)} plug solids from {plugs_step}")
    failed = False
    stand_ins = []
    on_board = list(board_solids)
    if (enc_root / "stand-ins.step").exists():
        extra = import_step(str(enc_root / "stand-ins.step")).solids()
        solids += list(extra)
        on_board += list(extra)
        stand_ins = json.loads((enc_root / "stand-ins.json").read_text())
        print(f"collide: plus {len(extra)} stand-in blocks (for parts without a 3D model, or besides one): {', '.join(stand_ins)}")
    own_placement = placement is None
    if own_placement:
        placement = build / "fab" / f"{name}-cpl-jlcpcb.csv"
    elif not placement.exists():
        print(f"collide: placement file {placement} not found")
        return 1
    if placement.exists() and (board_step.parent == placement.parent or not own_placement):
        modelled = set(re.findall(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('[^']*','([^']*)'", board_step.read_text(errors="ignore")))
        missing = sorted({row["Designator"] for row in csv.DictReader(placement.open())} - modelled - set(stand_ins))
        if missing:
            print(f"collide: populated parts without a 3D model, not checked: {', '.join(missing)}")
            failed = bool(stand_ins)
    open_step = enc_root / "plugs-lid-open.step"
    open_plugs = []
    if open_step.exists():
        open_plugs = list(import_step(str(open_step)).solids())
        print(f"collide: plus {len(open_plugs)} solids from {open_step}, lid off")

    solids_bb = solid_bboxes(solids)
    open_bb = solid_bboxes(open_plugs)
    on_board_bb = solid_bboxes(on_board)
    for path in parts:
        part = import_step(str(path))
        hits = overlaps(solids, part, solids_bb)
        if path.stem != "lid":
            hits += [(v, len(solids) + i, c) for v, i, c in overlaps(open_plugs, part, open_bb)]
        failed |= report(path.stem, hits, "board or plug solid(s)")
    for i, plug in enumerate(open_plugs):
        failed |= report(f"lid-off plug solid {i} against the board", overlaps(on_board, plug, on_board_bb), "board solid(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collision check between board STEP and enclosure parts.")
    parser.add_argument("board")
    parser.add_argument("--enclosure-dir", type=Path, default=None, help="directory holding enclosure/, plugs.step, stand-ins.step (default: build/<board>)")
    parser.add_argument("--placement", type=Path, default=None, help="placement file whose parts must be in the board STEP or a stand-in (default: the board's own from `make fab`)")
    args = parser.parse_args()
    sys.exit(main(args.board, args.enclosure_dir, args.placement))
