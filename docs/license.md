# Licenses

Decided by the owner on 2026-11-14. The repository is public on GitHub, on purpose, since
November 2026 at the latest (fabricators had found it by 2026-11-19). How the points that were
open before publishing were settled is in [Publication](#publication).

Copyright (c) 2026 The irrigation_controller authors. The full texts are in [`LICENSES/`](../LICENSES/).

| Content | License | SPDX |
|---|---|---|
| Hardware: board sources and generated KiCad files (`boards/`), `lib/` except fetched LCSC parts and copied KiCad library files, enclosure models | CERN Open Hardware Licence v2, Permissive | `CERN-OHL-P-2.0` |
| Software: firmware, `tools/`, `scripts/`, `Makefile` | MIT | `MIT` |
| Documentation (`docs/`, READMEs) | Creative Commons Attribution 4.0 | `CC-BY-4.0` |

Two kinds of content are not covered by the table:

- **Fetched LCSC/EasyEDA parts** (`lib/lcsc/`, and the copies of these footprints and their
  embedded 3D models inside `boards/*/eda/`) are not licensed under any of the licenses above.
  Four footprints in `lib/lcsc/` are KiCad's with an EasyEDA model; for them only the model is
  meant. See point 1 below.
- **KiCad library files** copied into `lib/kicad/` stay under KiCad's library license,
  [CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) with its exception for designs.
  See point 2 below.

## Why permissive

- The design is a small, purpose-built garden controller. Its value to others is as a reference
  and a starting point; a reciprocal license (CERN-OHL-S, GPL) mostly deters that reuse and is only
  worth it if someone would enforce it.
- CERN-OHL-P is written for hardware: it covers the patent grant and the "as is" disclaimer for
  physical products that MIT does not address, and it only asks for attribution notices to be kept.
- MIT for software matches Zener, build123d's ecosystem and ESPHome examples, and keeps firmware
  snippets reusable without questions.
- The alternative, if derived boards should stay open: `CERN-OHL-S-2.0` for hardware and `GPL-3.0`
  for firmware. That is a deliberate choice for reciprocity, with the cost above.

## Publication

Before publishing, five points were listed as open. Each was checked on 2026-12-17 against the
public state (`main` at `d4fa479`, 67 commits, one branch).

1. **Fetched LCSC/EasyEDA parts: accepted, marked as not openly licensed.** `lib/lcsc/` holds
   one symbol library and ten footprints with embedded STEP models (on 2026-12-17), converted from EasyEDA's
   library with `scripts/fetch-lcsc.sh`. Nine of them are on a board, so the generated board
   files in `boards/*/eda/` carry copies of these footprints and their models as well. EasyEDA's
   terms (easyeda.com/page/legal, version of 2026-09-21, section VII "Copyright and Intellectual
   Property") say the platform's content belongs to EasyEDA or its licensors and may not be
   copied, distributed or published; they grant no right to redistribute library parts, and
   they do not distinguish the system library from user content. LCSC's terms cover orders only.
   The owner decided on 2026-12-17 to accept this rather than redraw the parts: the files stay,
   they are excluded from the open licenses above, and they are removed if EasyEDA or LCSC
   objects. Removing them later does not take them out of the history or out of existing
   clones; redrawing them from datasheets and KiCad's library would be the way to a repository
   that is open throughout.
   Since 2026-12-18 `lib/lcsc/` also holds the controller's two AC fuses, fetched the same way,
   and copies of four KiCad footprints (USB socket, button, 1812 fuse, VSON-8) with EasyEDA's 3D
   models embedded, because KiCad 10.0.1 ships no model for them
   ([`lib/README.md`](../lib/README.md)). Those four stay KiCad's footprints under point 2; only
   their models fall under this point. That is sixteen footprints in all. EasyEDA's terms grant no
   right to publish these models either. They are kept on the terms of the decision above, put
   to the owner with the controller's layout; without them the four parts are missing from
   renders and the collision check again.
2. **KiCad library content: nothing to do.** Copies inside the generated files (`boards/*/eda/`)
   fall under KiCad's exception that designs using the libraries are not bound by CC-BY-SA. The
   copies in `lib/kicad/` are library files themselves and stay under CC-BY-SA 4.0, linked above.
3. **Git history: accepted.** Every commit carries the owner's name and e-mail address as author
   and committer, and nine commit messages link to demo pages that show the name. The repository
   is under the owner's own GitHub account and has been public since November 2026; rewriting
   the history now would not reach copies already made. Kept as it is.
4. **Private data: done, nothing found.** The check from `CLAUDE.md` ("No private data") ran over
   every commit, binary files included, and found only its own line in `CLAUDE.md`. A wider
   search over every commit (personal names, home directories, Wi-Fi names, passwords, keys,
   tokens, any IPv4 address) and over all commit messages found nothing either; the only
   addresses are `127.0.0.1` of the firmware test bench and a datasheet section number. The only
   occurrences of the owner's account name are the repository name in generated library names
   (`sadilek_irrigation_controller_lib_…`) and the demo links of point 3.
5. **Tools are not redistributed: nothing to do.** Freerouting (GPL-3.0) and Konnect (AGPL-3.0)
   are downloaded by `scripts/setup.sh` into `.tools/`, which git ignores, so their licenses do
   not affect the repository.

## Conventions

- New source files do not need a header; the table above assigns a license by path. A file that
  leaves the repository on its own (a published STL, a firmware release) carries an
  `SPDX-License-Identifier` line or a note naming its license.
- Before adding a part to `lib/lcsc/`, look for it in KiCad's library first (`lib/README.md`): a
  new LCSC part adds to what point 1 above leaves outside the open licenses.
- The repository is public: the check from `CLAUDE.md` ("No private data") runs before every
  commit, since whatever is pushed cannot be taken back.
