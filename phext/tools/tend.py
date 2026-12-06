#!/usr/bin/env python3
# Copyright (c) 2026 Phext, Inc.
"""Tend a WikiBonsai garden in phext form -- the phext form of tendr.

  tend.py check <garden.phext>   run the tending checks, print a report
  tend.py build <garden.phext>   regenerate the derived scrolls (index
                                 and caudex) in place

Checks (vocabulary is upstream's, docs/TERMS.md):
  errors   -- a tree-manifest entry naming a scroll that does not exist
              (phext has no tombstones: an emptied scroll is a deleted
              scroll, and reads back as missing);
              a malformed CAML attribute line; a stale or missing derived
              scroll (index / caudex garden-hash mismatch).
  warnings -- zombie wikirefs (refs with no scroll yet; legal upstream,
              tracked so they can be created later);
              orphan entries (docs with no place in the semantic tree);
              isolate docs (no web references in or out);
              duplicate attribute keys in one scroll;
              entries with no : title :: attribute.
Exit code is 1 iff there are errors.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import wbcore


def load(path):
    data = Path(path).read_bytes()
    return data, wbcore.explode(data)


def check(scrolls):
    errors, warnings = [], []

    if wbcore.INDEX_COORD not in scrolls or wbcore.CAUDEX_COORD not in scrolls:
        errors.append("derived scroll missing (index and/or caudex); "
                      "run: tend.py build")
        docs, _ = [], None
        return errors, warnings, docs
    docs, index_hash = wbcore.docs_from_phext(scrolls)
    for d in docs:
        if d["scroll"] is None:
            errors.append(
                f"index names missing scroll @{d['coord']} ({d['stem']})")
    docs = [d for d in docs if d["scroll"] is not None]
    caudex_hash = wbcore.parse_caudex_hash(scrolls[wbcore.CAUDEX_COORD])
    actual_hash = wbcore.garden_hash(
        [{"coord": d["coord"], "scroll": d["scroll"]} for d in docs])
    if index_hash != actual_hash or caudex_hash != actual_hash:
        errors.append("derived scrolls are stale (garden-hash mismatch); "
                      "run: tend.py build")

    coord_to_stem = {d["coord"]: d["stem"] for d in docs}
    by_coord = {d["coord"]: d for d in docs}

    # tree manifest: entries naming missing scrolls are corruption
    fragments, named, tree_zombies = wbcore.parse_manifest(
        scrolls[wbcore.TREE_COORD], coord_to_stem)
    for coord in named:
        if not scrolls.get(coord):  # absent, or emptied = deleted
            errors.append(
                f"tree entry names missing scroll @{coord}")
    for stem in tree_zombies:
        warnings.append(f"tree entry is a zombie: [[{stem}]] (no scroll yet)")

    # web edges, recomputed from the scrolls (the caudex is a cache)
    edges = []
    for d in docs:
        edges.extend(wbcore.extract_edges(d["scroll"], d["coord"]))
    out_refs = {d["coord"]: 0 for d in docs}
    in_refs = {d["coord"]: 0 for d in docs}
    zombie_refs = {}
    for frm, kind, typ, target in edges:
        out_refs[frm] += 1
        if target.startswith("@"):
            if target[1:] in in_refs:
                in_refs[target[1:]] += 1
        else:
            zombie_refs.setdefault(target, []).append((frm, kind, typ))
    for stem, refs in sorted(zombie_refs.items()):
        whence = ", ".join(
            f"@{frm} ({coord_to_stem.get(frm, frm)}"
            + (f", attr {typ}" if kind == "attr" else f", {kind}")
            + ")" for frm, kind, typ in refs)
        warnings.append(f"zombie wikiref [[{stem}]] -- referenced by {whence}")

    # docstates: orphans (no tree place) and isolates (no web refs)
    in_tree = set()
    for entries in fragments.values():
        for _depth, stem in entries:
            coord = next((c for c, s in coord_to_stem.items() if s == stem),
                         None)
            if coord:
                in_tree.add(coord)
    for d in docs:
        if d["doctype"] == "entry" and d["coord"] not in in_tree:
            warnings.append(
                f"orphan scroll @{d['coord']} ({d['stem']}): "
                "entry with no place in the semantic tree")
        if d["doctype"] == "entry" and out_refs[d["coord"]] == 0 \
                and in_refs[d["coord"]] == 0:
            warnings.append(
                f"isolate scroll @{d['coord']} ({d['stem']}): "
                "no web references in or out")

    # attribute lint
    for d in docs:
        seen = {}
        for i, line in enumerate(d["scroll"].split("\n")):
            if line.startswith(":"):
                m = wbcore.ATTR_RE.match(line)
                if not m:
                    errors.append(
                        f"malformed attribute line in @{d['coord']} "
                        f"({d['stem']}) line {i + 1}: {line!r}")
                else:
                    key = m.group(1).strip()
                    if key in seen:
                        warnings.append(
                            f"duplicate attribute : {key} :: in "
                            f"@{d['coord']} ({d['stem']})")
                    seen[key] = True
        if d["doctype"] == "entry" and "title" not in seen:
            warnings.append(
                f"entry @{d['coord']} ({d['stem']}) has no : title :: "
                "attribute")
    return errors, warnings, docs


def report(path):
    _data, scrolls = load(path)
    errors, warnings, docs = check(scrolls)
    print(f"garden: {path}")
    print(f"scrolls: {len(scrolls)} total, {len(docs)} notes")
    print(f"ERRORS ({len(errors)}):")
    for e in errors:
        print(f"  error: {e}")
    print(f"WARNINGS ({len(warnings)}):")
    for w in warnings:
        print(f"  warning: {w}")
    if not errors:
        print("derived indexes: fresh")
    return 1 if errors else 0


def build(path):
    _data, scrolls = load(path)
    docs, _ = wbcore.docs_from_phext(scrolls)
    for d in docs:  # titles are re-derived from the scrolls themselves
        d["title"] = wbcore.title_of(d["attrs"], d["stem"])
    ghash = wbcore.garden_hash(docs)
    scrolls[wbcore.INDEX_COORD] = wbcore.index_text(docs, ghash)
    scrolls[wbcore.CAUDEX_COORD] = wbcore.caudex_text(docs, ghash)
    Path(path).write_bytes(wbcore.implode(scrolls))
    print(f"rebuilt derived scrolls in {path} (garden-hash {ghash[:12]}...)")
    return 0


def main(argv):
    if len(argv) != 2 or argv[0] not in ("check", "build"):
        print(__doc__)
        return 2
    return report(argv[1]) if argv[0] == "check" else build(argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
