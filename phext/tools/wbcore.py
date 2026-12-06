#!/usr/bin/env python3
# Copyright (c) 2026 Phext, Inc.
"""WikiBonsai on phext -- core library.

A WikiBonsai garden (upstream: a directory of markdown files using
[[wikirefs]], CAML `:colon::attributes`, and index-doc outlines that form a
semantic tree) re-derived on the phext substrate:

  - the garden is one phext; each doc is a scroll at a 9D coordinate;
  - wikirefs inside scroll text are coordinate references, [[@coord]];
    unresolved refs (upstream "zombies") stay title references, [[stem]];
  - title -> coordinate resolution lives in a derived index scroll;
  - the semantic tree is a manifest scroll that NAMES addresses in order
    (a scroll is a peer; a coordinate is an address, not a path);
  - the caudex (relationship index) is a derived scroll of edge lines.

Phext byte semantics (per libphext / phext.io): scrolls are separated by
delimiter bytes, highest to lowest --
  0x01 Library, 0x1F Shelf, 0x1E Series, 0x1D Collection, 0x1C Volume,
  0x1A Book, 0x19 Chapter, 0x18 Section, 0x17 Scroll.
Hitting a delimiter increments that level and resets all lower levels to 1.
Coordinates are 1-indexed; the first scroll sits at 1.1.1/1.1.1/1.1.1.

Python 3 standard library only.
"""

import hashlib
import re
from pathlib import Path

LEVEL_BYTES = [0x01, 0x1F, 0x1E, 0x1D, 0x1C, 0x1A, 0x19, 0x18, 0x17]
BYTE_TO_LEVEL = {b: i for i, b in enumerate(LEVEL_BYTES)}

# Fixed scrolls of every garden phext (Library 1, all other components 1).
HOME_COORD = "1.1.1/1.1.1/1.1.1"
INDEX_COORD = "1.1.1/1.1.1/1.1.2"
TREE_COORD = "1.1.1/1.1.1/1.1.3"
CAUDEX_COORD = "1.1.1/1.1.1/1.1.4"
FIXED_COORDS = {HOME_COORD, INDEX_COORD, TREE_COORD, CAUDEX_COORD}
FIRST_NOTE_SCROLL = 5


# ---------------------------------------------------------------- phext io

def parse_coord(s):
    parts = s.replace("/", ".").split(".")
    assert len(parts) == 9, f"coordinate must have 9 components: {s}"
    vals = tuple(int(p) for p in parts)
    assert all(v >= 1 for v in vals), f"no coordinate component below 1: {s}"
    return vals


def fmt(c):
    return f"{c[0]}.{c[1]}.{c[2]}/{c[3]}.{c[4]}.{c[5]}/{c[6]}.{c[7]}.{c[8]}"


def scroll_coord(n):
    """The nth scroll of 1.1.1/1.1.1 (the garden's home shelf)."""
    return fmt((1, 1, 1, 1, 1, 1, 1, 1, n))


def implode(scrolls):
    """{coord-string: text} -> phext bytes. Coordinates must be reachable
    by the forward walk (sorted order guarantees this)."""
    items = sorted((parse_coord(k), v) for k, v in scrolls.items())
    out = bytearray()
    state = [1] * 9
    for target, text in items:
        for lvl in range(9):
            while state[lvl] < target[lvl]:
                out.append(LEVEL_BYTES[lvl])
                state[lvl] += 1
                for j in range(lvl + 1, 9):
                    state[j] = 1
        assert tuple(state) == target, (state, target)
        out += text.encode("utf-8")
    return bytes(out)


def explode(data):
    """Phext bytes -> {coord-string: text}. Inverse of implode."""
    scrolls = {}
    state = [1] * 9
    buf = bytearray()
    current = fmt(state)
    for b in data:
        lvl = BYTE_TO_LEVEL.get(b)
        if lvl is None:
            buf.append(b)
        else:
            scrolls[current] = buf.decode("utf-8")
            buf = bytearray()
            state[lvl] += 1
            for j in range(lvl + 1, 9):
                state[j] = 1
            current = fmt(state)
    scrolls[current] = buf.decode("utf-8")
    return scrolls


def assert_phext_safe(text, where):
    bad = sorted({b for b in text.encode("utf-8")} & set(LEVEL_BYTES))
    assert not bad, f"{where}: text contains phext delimiter bytes {bad}"


# ------------------------------------------------------- markdown garden

# CAML attribute line: `: key :: value` (value may be empty, may hold refs).
ATTR_RE = re.compile(r"^:[ \t]*([^:]+?)[ \t]*::[ \t]?(.*?)[ \t]*$")
# A wikiref: [[stem]], an embed: ![[stem]]; in phext form: [[@coord]].
REF_RE = re.compile(r"(!?)\[\[([^\[\]]+)\]\]")
# A tree-outline line in an index doc: a list item that is only a wikiref.
OUTLINE_RE = re.compile(r"^([ \t]*)- \[\[([^\[\]]+)\]\][ \t]*$")

DOCTYPE_RANK = {"index": 0, "template": 1}


def doctype_of(relpath):
    """Upstream convention: filename prefixes name the doctype --
    `i.` index, `t.` template, any other dotted prefix (`bk.`) is a
    user doctype of that name; unprefixed files are entries."""
    stem = Path(relpath).stem
    if "." in stem:
        prefix = stem.split(".", 1)[0]
        if prefix == "i":
            return "index", stem
        if prefix == "t":
            return "template", stem
        return prefix, stem
    return "entry", stem


def parse_attrs(text):
    """All CAML attribute lines in a text: [(key, value, lineno)]."""
    attrs = []
    for i, line in enumerate(text.split("\n")):
        m = ATTR_RE.match(line)
        if m:
            attrs.append((m.group(1).strip(), m.group(2), i))
    return attrs


def title_of(attrs, stem):
    for key, value, _ in attrs:
        if key == "title" and value:
            return value.strip().strip('"')
    return stem


def parse_doc(text, doctype):
    """Split a markdown doc into (attrs, outline, body).

    Attribute lines stay in the body (they are the doc's attribute lines,
    wherever they occur). For index docs, outline lines (list items that
    are a single wikiref) are lifted out: they belong to the tree, and in
    phext form they live in the tree manifest scroll. Everything else is
    preserved byte for byte.
    """
    attrs = parse_attrs(text)
    outline = []
    body_lines = []
    for line in text.split("\n"):
        if doctype == "index":
            om = OUTLINE_RE.match(line)
            if om:
                outline.append((len(om.group(1)) // 2, om.group(2)))
                continue
        body_lines.append(line)
    return attrs, outline, "\n".join(body_lines)


def rewrite_refs_to_coords(text, stem_to_coord):
    def sub(m):
        bang, target = m.group(1), m.group(2)
        if target.startswith("@"):
            return m.group(0)
        coord = stem_to_coord.get(target)
        if coord:
            return f"{bang}[[@{coord}]]"
        return m.group(0)  # zombie: no scroll exists; stays a title ref

    return REF_RE.sub(sub, text)


def rewrite_refs_to_stems(text, coord_to_stem):
    def sub(m):
        bang, target = m.group(1), m.group(2)
        if target.startswith("@"):
            stem = coord_to_stem.get(target[1:])
            if stem:
                return f"{bang}[[{stem}]]"
        return m.group(0)

    return REF_RE.sub(sub, text)


def extract_edges(body, from_coord):
    """Web relationships in a (phext-form) scroll body.

    Returns [(from_coord, kind, type, target)] where kind is attr / link /
    embed, type is the CAML attribute key for attrs else "-", and target
    is "@coord" for a resolved ref or the bare stem for a zombie.
    """
    edges = []
    for line in body.split("\n"):
        am = ATTR_RE.match(line)
        for m in REF_RE.finditer(line):
            bang, target = m.group(1), m.group(2)
            if bang:
                kind, typ = "embed", "-"
            elif am:
                kind, typ = "attr", am.group(1).strip()
            else:
                kind, typ = "link", "-"
            edges.append((from_coord, kind, typ, target))
    return edges


# ------------------------------------------------------------- the garden

def load_garden(garden_dir):
    """Read a markdown garden directory into doc dicts with coordinates
    assigned deterministically: index docs, then templates, then all
    other doctypes, each group sorted by relative path; scrolls numbered
    from FIRST_NOTE_SCROLL in 1.1.1/1.1.1. (Assignment order is a
    conversion convention only -- a coordinate is an address, not a path,
    and carries no hierarchical meaning.)"""
    garden_dir = Path(garden_dir)
    files = sorted(
        p for p in garden_dir.rglob("*.md")
        if not any(part.startswith(".") for part in p.parts)
    )
    docs = []
    for p in files:
        relpath = p.relative_to(garden_dir).as_posix()
        text = p.read_text(encoding="utf-8")
        assert_phext_safe(text, relpath)
        doctype, stem = doctype_of(relpath)
        attrs, outline, body = parse_doc(text, doctype)
        docs.append({
            "relpath": relpath, "stem": stem, "doctype": doctype,
            "attrs": attrs, "outline": outline, "body": body,
            "title": title_of(attrs, stem),
        })
    docs.sort(key=lambda d: (DOCTYPE_RANK.get(d["doctype"], 2), d["relpath"]))
    stem_to_coord = {}
    for i, d in enumerate(docs):
        d["coord"] = scroll_coord(FIRST_NOTE_SCROLL + i)
        stem_to_coord[d["stem"]] = d["coord"]
    for d in docs:
        d["scroll"] = rewrite_refs_to_coords(d["body"], stem_to_coord)
    return docs


def garden_hash(docs):
    """Hash of the note scrolls only -- the derived scrolls carry it so
    staleness is checkable."""
    return hashlib.sha256(
        implode({d["coord"]: d["scroll"] for d in docs})).hexdigest()


def home_text(docs):
    return (
        "# a wikibonsai garden, in phext form.\n"
        "#\n"
        "# the garden is this phext. every note is a scroll at a 9d\n"
        "# coordinate; scrolls are peers -- a coordinate is an address,\n"
        "# not a path. wikirefs in scroll text are coordinate references\n"
        "# ([[@coord]]); a ref with no scroll yet stays a title ref\n"
        "# ([[stem]]) -- upstream's zombie, kept as a first-class citizen.\n"
        "#\n"
        f"# notes: {len(docs)} (scrolls {FIRST_NOTE_SCROLL}.."
        f"{FIRST_NOTE_SCROLL + len(docs) - 1} of 1.1.1/1.1.1)\n"
        f"# index scroll: @{INDEX_COORD} (derived)\n"
        f"# tree manifest: @{TREE_COORD}\n"
        f"# caudex scroll: @{CAUDEX_COORD} (derived)\n"
        "# derived scrolls are regenerated, never hand-edited:\n"
        "#   phext/tools/tend.py build <garden.phext>\n"
        "# conversion tooling: copyright (c) 2026 Phext, Inc.\n"
        "# garden content remains its gardener's.\n"
    )


def index_text(docs, ghash):
    lines = [
        "# index -- derived scroll: title -> coordinate resolution.",
        "# never hand-edit; regenerate with tend.py build or convert.py.",
        f"# garden-hash: {ghash}",
        "# stem | title | doctype | coordinate | file",
    ]
    for d in docs:
        lines.append(
            f"{d['stem']} | {d['title']} | {d['doctype']} | "
            f"{d['coord']} | {d['relpath']}")
    return "\n".join(lines) + "\n"


def caudex_text(docs, ghash):
    edges = []
    for d in docs:
        edges.extend(extract_edges(d["scroll"], d["coord"]))
    edges.sort(key=lambda e: (parse_coord(e[0]), e[1], e[2], e[3]))
    lines = [
        "# caudex -- derived scroll: the relationship index (the web).",
        "# never hand-edit; regenerate with tend.py build or convert.py.",
        f"# garden-hash: {ghash}",
        "# edge @from <kind> <attr-type|-> <@to|zombie:stem>",
    ]
    for frm, kind, typ, target in edges:
        tgt = target if target.startswith("@") else f"zombie:{target}"
        lines.append(f"edge @{frm} {kind} {typ} {tgt}")
    return "\n".join(lines) + "\n"


def manifest_text(docs):
    """The semantic tree as one scroll naming addresses in order.

    One fragment per index doc; a fragment's lines are that doc's outline
    with each wikiref replaced by the coordinate it names. Indentation
    records outline depth as data in this scroll -- the named scrolls are
    not inside anything; naming is not nesting.
    """
    stem_to_coord = {d["stem"]: d["coord"] for d in docs}
    index_docs = [d for d in docs if d["doctype"] == "index"]
    root = next((d for d in index_docs if d["stem"] == "i.bonsai"), None)
    ordered = ([root] if root else []) + [d for d in index_docs if d is not root]
    lines = [
        "# tree manifest -- the semantic tree, as an ordered naming of",
        "# addresses. this scroll is a peer of every scroll it names.",
        "# fragments: one per index doc, root fragment first.",
    ]
    for d in ordered:
        lines.append(f"fragment @{d['coord']} {d['stem']}")
        for depth, target in d["outline"]:
            coord = stem_to_coord.get(target)
            addr = f"@{coord}" if coord else f"@zombie:{target}"
            lines.append(f"{'  ' * depth}- {addr} {target}")
    return "\n".join(lines) + "\n"


def garden_to_phext(garden_dir):
    """Markdown garden directory -> (phext bytes, docs)."""
    docs = load_garden(garden_dir)
    ghash = garden_hash(docs)
    scrolls = {
        HOME_COORD: home_text(docs),
        INDEX_COORD: index_text(docs, ghash),
        TREE_COORD: manifest_text(docs),
        CAUDEX_COORD: caudex_text(docs, ghash),
    }
    for d in docs:
        scrolls[d["coord"]] = d["scroll"]
    return implode(scrolls), docs


# ------------------------------------------------------- phext-side reads

def parse_index(text):
    """Index scroll -> (rows, garden_hash). Rows are doc dicts without
    body/scroll filled in."""
    rows, ghash = [], None
    for line in text.split("\n"):
        if line.startswith("#"):
            if "garden-hash:" in line:
                ghash = line.split("garden-hash:", 1)[1].strip()
            continue
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        assert len(parts) == 5, f"index line malformed: {line!r}"
        stem, title, doctype, coord, relpath = parts
        rows.append({"stem": stem, "title": title, "doctype": doctype,
                     "coord": coord, "relpath": relpath})
    return rows, ghash


def parse_caudex_hash(text):
    for line in text.split("\n"):
        if "garden-hash:" in line:
            return line.split("garden-hash:", 1)[1].strip()
    return None


def parse_manifest(text, coord_to_stem):
    """Tree manifest -> (fragments, named_coords, zombie_stems).
    fragments: {index stem: [(depth, target stem)]}."""
    fragments, named, zombies = {}, [], []
    current = None
    for line in text.split("\n"):
        if line.startswith("#") or not line.strip():
            continue
        if line.startswith("fragment "):
            parts = line.split()
            current = coord_to_stem.get(parts[1][1:], parts[2])
            fragments[current] = []
            continue
        m = re.match(r"^([ \t]*)- (\S+) (\S+)$", line)
        assert m, f"manifest line malformed: {line!r}"
        indent, addr, _title = m.groups()
        depth = len(indent) // 2
        if addr.startswith("@zombie:"):
            stem = addr[len("@zombie:"):]
            zombies.append(stem)
        else:
            coord = addr[1:]
            named.append(coord)
            stem = coord_to_stem.get(coord, addr)
        if current is not None:
            fragments[current].append((depth, stem))
    return fragments, named, zombies


def docs_from_phext(scrolls):
    """Reconstruct doc dicts (with scroll text) from a garden phext's
    index scroll + note scrolls."""
    rows, ghash = parse_index(scrolls[INDEX_COORD])
    docs = []
    for row in rows:
        row = dict(row)
        # An emptied scroll is a deleted scroll: phext has no tombstones,
        # so a note whose text is gone (or whose coordinate is absent)
        # reads back as missing.
        text = scrolls.get(row["coord"])
        row["scroll"] = text if text else None
        row["attrs"] = parse_attrs(row["scroll"] or "")
        docs.append(row)
    return docs, ghash


def phext_to_garden(data, out_dir):
    """Phext bytes -> markdown garden written under out_dir.
    Returns the list of relative paths written."""
    scrolls = explode(data)
    docs, _ = docs_from_phext(scrolls)
    coord_to_stem = {d["coord"]: d["stem"] for d in docs}
    fragments, _, _ = parse_manifest(scrolls[TREE_COORD], coord_to_stem)
    out_dir = Path(out_dir)
    written = []
    for d in docs:
        body = rewrite_refs_to_stems(d["scroll"], coord_to_stem)
        if d["doctype"] == "index":
            outline = fragments.get(d["stem"], [])
            if outline:
                if not body.endswith("\n"):
                    body += "\n"
                body += "".join(
                    f"{'  ' * depth}- [[{stem}]]\n" for depth, stem in outline)
        path = out_dir / d["relpath"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        written.append(d["relpath"])
    return written
