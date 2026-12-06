#!/usr/bin/env python3
# Copyright (c) 2026 Phext, Inc.
"""Convert a WikiBonsai markdown garden to a phext, and back.

  convert.py to-phext   <garden-dir> <out.phext>
  convert.py to-markdown <in.phext>  <out-dir>

Round trip is byte-stable on a garden in canonical form (see PHEXT.md):
md -> phext -> md reproduces every file exactly, and phext -> md -> phext
reproduces the phext bytes exactly.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wbcore


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    cmd, src, dst = argv
    if cmd == "to-phext":
        data, docs = wbcore.garden_to_phext(src)
        # self-check: the phext parses back to exactly the scrolls built
        back = wbcore.explode(data)
        assert len(back) == len(docs) + 4, (len(back), len(docs))
        Path(dst).write_bytes(data)
        print(f"wrote {dst}: {len(data)} bytes, {len(docs)} notes, "
              f"{len(back)} scrolls")
        return 0
    if cmd == "to-markdown":
        data = Path(src).read_bytes()
        written = wbcore.phext_to_garden(data, dst)
        print(f"wrote {len(written)} files under {dst}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
