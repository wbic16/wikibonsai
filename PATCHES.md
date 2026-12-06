# PATCHES.md — fork record

This repository is a fork of upstream WikiBonsai. This file is the
complete record of what diverges from upstream and why. Nothing here
claims upstream's work as ours.

## Fork point

- Upstream: `wikibonsai/wikibonsai` (by manunamz), mirrored to
  `wbic16/wikibonsai`.
- Fork point commit: `9c978894950ddabd3093ba576a518bb599438d66`
  ("clean: readme."), the upstream HEAD at the time of the fork
  (verified 2026-12-06: the mirror's `exo` was identical to upstream
  HEAD before this work began).

## Kept from upstream — unmodified

Everything upstream shipped, kept as the reference record of the design:

- `docs/` — the design, philosophy, terminology, and usage documents.
  The rebuild's concepts and vocabulary come from here.
- `trees/` — upstream's example semantic trees (website nav form).
- `src/`, `static/`, `index.ts`, and the Svelte site configuration —
  upstream's website. Not ported; see "Not rebuilt" in PHEXT.md.
- `CITATION.bib`, `CONTRIBUTING.md`, `LICENSE.md`, `package.json`, and
  the rest of the upstream tree.

## Changed

- `README.md` — one section added ("This Fork: WikiBonsai on Phext")
  pointing at PHEXT.md and this file. The only upstream file touched;
  upstream's text is otherwise intact below it.

## Added — ours

Copyright (c) 2026 Phext, Inc.:

- `PHEXT.md` — the design of the rebuild: upstream mechanic → phext
  form, concept by concept, with the decisions recorded.
- `PATCHES.md` — this file.
- `phext/tools/wbcore.py` — the garden model and phext I/O
  (implode/explode per libphext byte semantics).
- `phext/tools/convert.py` — markdown garden ⇄ phext converter,
  round-trip byte-stable on canonical gardens.
- `phext/tools/tend.py` — the tend checks (zombies, orphans, isolates,
  tree entries naming missing scrolls, attribute lint, derived-scroll
  freshness) and derived-scroll regeneration.
- `phext/tests/` — the test suite and its fixture garden (built from
  the worked example in upstream's `docs/USE.md`).

No upstream code was ported: the converter and tend tools are new,
Python 3 standard library only.

## The divergence in one line

Upstream: a garden is a directory of markdown files, addressed by
filename. Here: a garden is one phext, addressed by 9D coordinate —
wikirefs are coordinate references, the semantic tree is a manifest
scroll naming addresses, and the caudex is a derived scroll. Concepts,
specs, and vocabulary are upstream's; the substrate is phext.
