# WikiBonsai on Phext

<!-- Copyright (c) 2026 Phext, Inc. -->

This document describes the phext rebuild of WikiBonsai: the same
mechanics upstream WikiBonsai (by manunamz) defines for a directory of
markdown files, re-derived on the [phext](https://phext.io) substrate —
plain text addressed in nine dimensions. Upstream's design documents
(`docs/DESIGN.md`, `docs/TERMS.md`, `docs/USE.md`, `docs/PHILOSOPHY.md`)
remain the conceptual record; this file is the mapping onto phext and the
record of the decisions the mapping required. The fork record is in
[PATCHES.md](PATCHES.md).

Tooling language: **Python 3, standard library only** (`phext/tools/`).
Upstream builds on "standardization bedrock" — raw text in markdown; the
rebuild keeps that discipline one layer down: raw text in phext, and a
stdlib-only toolchain with no dependencies to audit.

## The mapping, concept by concept

| Upstream mechanic | Phext form |
| --- | --- |
| The garden / vault (a directory of markdown files) | One `.phext` file. The garden is Library 1 of the phext. |
| A doc (one markdown file, one word-sense) | One **scroll** at a 9D coordinate (`Library.Shelf.Series/Collection.Volume.Book/Chapter.Section.Scroll`). The scroll's text is the doc's text, refs rewritten (below). |
| Doctypes (`i.` index, `t.` template, `bk.` book, unprefixed entries) | Unchanged conventions, recorded per scroll in the index scroll. Prefix rules live in `wbcore.doctype_of`. |
| Wikilink `[[target]]` | A **coordinate reference** in scroll text: `[[@1.1.1/1.1.1/1.1.10]]`. |
| Wikiembed `![[target]]` | `![[@coord]]`. |
| Wikiattr `: type :: [[target]]` | The same CAML line inside the scroll, its value refs rewritten to `[[@coord]]`. In the caudex it is an edge of kind `attr` with that type. |
| CAML `:colon::attributes` | **Attribute lines inside the scroll**, exactly as upstream writes them, parsed phext-natively: a line beginning with `:` in the form `: key :: value`. No front-matter block, no sidecar file — attributes are scroll text. |
| Filename → doc resolution (wikirefs name file stems) | The **index scroll** (`1.1.1/1.1.1/1.1.2`): one line per note — stem, title, doctype, coordinate, original file path. Derived (below). |
| The semantic tree (outlines inside index docs; an index doc linked from an index doc is traversed in full, entries are leaves) | The **tree manifest scroll** (`1.1.1/1.1.1/1.1.3`): one fragment per index doc; each fragment is that doc's outline with every entry replaced by the coordinate it names, indentation recording outline depth. |
| Caudex (the relationship index/cache) | The **caudex scroll** (`1.1.1/1.1.1/1.1.4`): one `edge @from <kind> <type|-> <@to\|zombie:stem>` line per web relationship. Derived (below). |
| The web / graph view | The caudex edge list *is* the graph data: nodes are coordinates, edges are resolved wikirefs. Upstream's design asks for **fixed coordinates** for its memory palace (docs/DESIGN.md, "Graphical Visualization"); phext coordinates are fixed by construction. |
| Zombie (a wikiref whose doc does not exist) | The ref stays a **title reference** (`[[stem]]`) in scroll text — no coordinate exists to point at. The caudex records a `zombie:stem` edge; tend reports it. Zombies are legal, first-class, and creatable later, exactly as upstream intends. |
| Docstates: orphan (no tree place), isolate (no web refs) | Tend checks over the manifest + recomputed edges (`phext/tools/tend.py`). |
| tendr (CLI / VSCode extension / agent skill) | `tend.py`: runnable checks with a report, plus `build`, which regenerates the derived scrolls. |

## Layout of a garden phext

All scrolls live under `1.1.1/1.1.1` (Library 1; other libraries are
reserved for other gardens sharing the file). Four fixed scrolls:

- `1.1.1/1.1.1/1.1.1` — home: what this garden is, and the rules below.
- `1.1.1/1.1.1/1.1.2` — index (derived).
- `1.1.1/1.1.1/1.1.3` — tree manifest.
- `1.1.1/1.1.1/1.1.4` — caudex (derived).

Note scrolls follow from `1.1.1/1.1.1/1.1.5`. At conversion, coordinates
are assigned deterministically — index docs, then templates, then all
other doctypes, each group sorted by relative path — so the same garden
always converts to the same phext, byte for byte. The assignment order
is a conversion convention only: **a coordinate is an address, not a
path, and carries no hierarchical meaning.**

## Doctrine: the tree is a naming, not a nesting

Phext's standing rule is that nesting is an anti-pattern: every scroll is
a peer, a coordinate is not a path, and a scroll is not inside anything.
The semantic tree therefore does **not** become a hierarchy of
containers. It becomes what it already was upstream — a *separate
structure that names the docs in an order*: upstream keeps the tree in
dedicated index files precisely so it is not strewn across the
collection (docs/DESIGN.md, "Paperback Redundancy"). The manifest scroll
is a peer of every scroll it names; indentation in it is data recorded
in that one scroll, not containment of the named scrolls.

The same rule shapes the derived scrolls. The index and the caudex are
**generated from the garden, regenerable, and never hand-edited**. Each
carries a `garden-hash` (SHA-256 of the note scrolls) so staleness is a
checkable fact, not a suspicion: `tend.py check` recomputes the hash and
the edges from the scrolls themselves and treats the stored derived
scrolls as a cache. `tend.py build` regenerates them in place.

## Conversion and canonical form

```
python3 phext/tools/convert.py to-phext   <garden-dir> garden.phext
python3 phext/tools/convert.py to-markdown garden.phext <out-dir>
python3 phext/tools/tend.py    check       garden.phext
python3 phext/tools/tend.py    build       garden.phext
python3 -m unittest discover -s phext/tests
```

Round trip is byte-stable on a garden in canonical form, in both
directions (md → phext → md reproduces every file; phext → md → phext
reproduces the phext). Canonical form is the form upstream's own docs
use, with two recorded conventions of the converter:

1. In an index doc, the outline is the set of list items that consist of
   a single wikiref. On conversion those lines move to the tree
   manifest; on export they are written after the index doc's remaining
   content. (In upstream's examples the outline is the index doc's
   content after its attributes, so nothing moves in practice.)
2. Attribute lines keep their place in the doc; the converter does not
   reorder a doc's content. Only wikirefs are rewritten.

The test fixture (`phext/tests/fixture/garden/`) is the worked example
from upstream's `docs/USE.md` — the "How To Read A Book" garden with its
split tree, wikiattrs, and zombie refs — plus one orphan/isolate entry,
a book doc, and a template doc, to exercise the tend checks.

## What is deliberately NOT rebuilt

- **The Svelte site** (`src/`, `static/`, the trees/ website nav): a
  surface. A static generator on this substrate reads note scrolls, the
  manifest (for nav), and the caudex (for the graph) through libphext or
  SQ (`/api/v2/select`) and renders the same site; nothing in the
  substrate changes to support it.
- **The Jekyll plugins** (jekyll-bonsai, jekyll-wikilinks, jekyll-graph,
  jekyll-semtree — sibling upstream repos): surfaces over the file
  collection. On phext, their input is the exported markdown garden
  (`convert.py to-markdown`), which is byte-identical to the garden they
  already consume.
- **The VSCode extension**: an editor surface. Editors address scrolls
  by coordinate through the same libraries; tending is `tend.py`.

What replaces the substrate is only the substrate: where the garden
lives, how its parts address each other, and where its indexes come
from. The concepts, the vocabulary, and the design are upstream's.

## Decisions taken where the mapping was underdetermined

- **Zombies keep title references.** A coordinate reference requires a
  scroll; inventing placeholder scrolls for zombies would pollute the
  garden with empty notes and break upstream's "create it later" flow.
  The caudex makes zombies addressable as data (`zombie:stem`) without
  pretending they are scrolls.
- **The tree is one manifest scroll, fragments per index doc** — rather
  than keeping outlines inside the index scrolls — because the task of
  the tree is to be the garden's single ordering; upstream already
  treats it as separable from the docs it orders.
- **Docstate checks (orphan/isolate) apply to entries.** Index docs are
  the tree itself and templates are scaffolding; upstream's docstates
  describe a doc's place in tree and web, which is an entry's question.
- **Attribute lint is conservative**: a leading-colon line that is not
  `: key :: value` is an error; duplicate keys and missing entry titles
  are warnings. CAML reserves leading-colon lines; prose that begins
  with a colon is not valid CAML and is flagged rather than guessed at.
- **Deletion is emptying.** Phext has no tombstones: remove a note's
  text and its coordinate reads back as an empty scroll. Tend treats an
  empty (or absent) note scroll that the index or tree still names as
  missing, and reports it as an error — the phext form of upstream's
  broken-reference detection.
