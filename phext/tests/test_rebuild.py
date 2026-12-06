#!/usr/bin/env python3
# Copyright (c) 2026 Phext, Inc.
"""Tests for the WikiBonsai-on-phext rebuild (phext/tools/).

The fixture garden (tests/fixture/garden/) is the worked example from
upstream's own docs/USE.md -- the "How To Read A Book" garden with its
split semantic tree (i.bonsai + i.read), CAML attributes, wikiattrs,
zombie refs (reader, writer, question, answer, effort), one orphan and
isolate entry (inspectional-reading), a book doc, and a template doc.

Run from the repo root:  python3 -m unittest discover -s phext/tests
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
TOOLS = HERE.parent / "tools"
FIXTURE = HERE / "fixture" / "garden"
sys.path.insert(0, str(TOOLS))

import wbcore  # noqa: E402

# Deterministic assignment (PHEXT.md): index docs, templates, then the
# rest, each by relative path; scrolls numbered from 5 in 1.1.1/1.1.1.
EXPECTED_COORDS = {
    "i.bonsai": "1.1.1/1.1.1/1.1.5",
    "i.read": "1.1.1/1.1.1/1.1.6",
    "t.default": "1.1.1/1.1.1/1.1.7",
    "bk.how-to-read-a-book": "1.1.1/1.1.1/1.1.8",
    "4-levels-of-reading": "1.1.1/1.1.1/1.1.9",
    "active-reading": "1.1.1/1.1.1/1.1.10",
    "aided-discovery": "1.1.1/1.1.1/1.1.11",
    "demanding-reader": "1.1.1/1.1.1/1.1.12",
    "discovery": "1.1.1/1.1.1/1.1.13",
    "inspectional-reading": "1.1.1/1.1.1/1.1.14",
    "learn": "1.1.1/1.1.1/1.1.15",
    "read": "1.1.1/1.1.1/1.1.16",
    "unaided-discovery": "1.1.1/1.1.1/1.1.17",
}
ACTIVE = EXPECTED_COORDS["active-reading"]
DEMANDING = EXPECTED_COORDS["demanding-reader"]
READ = EXPECTED_COORDS["read"]


def run_tool(script, *args):
    return subprocess.run(
        [sys.executable, str(TOOLS / script), *args],
        capture_output=True, text=True)


class TestPhextIO(unittest.TestCase):
    def test_implode_explode_roundtrip(self):
        scrolls = {
            "1.1.1/1.1.1/1.1.1": "home\n",
            "1.1.1/1.1.1/1.1.2": "second\n",
            "1.1.1/1.1.1/1.2.1": "next section\n",
            "1.1.1/1.1.2/1.1.1": "next book\n",
            "1.1.2/1.1.1/1.1.1": "next volume\n",
        }
        self.assertEqual(wbcore.explode(wbcore.implode(scrolls)), scrolls)


class TestConversion(unittest.TestCase):
    def setUp(self):
        self.data, self.docs = wbcore.garden_to_phext(FIXTURE)
        self.scrolls = wbcore.explode(self.data)

    def test_coordinate_assignment(self):
        got = {d["stem"]: d["coord"] for d in self.docs}
        self.assertEqual(got, EXPECTED_COORDS)
        self.assertEqual(len(self.scrolls), len(EXPECTED_COORDS) + 4)

    def test_refs_become_coordinate_references(self):
        body = self.scrolls[ACTIVE]
        self.assertIn(f": attribute-of :: [[@{DEMANDING}]]", body)
        self.assertIn(f": tag :: [[@{READ}]]", body)
        self.assertIn(f"- what a [[@{DEMANDING}]] does.", body)
        # zombies have no scroll; they stay title references
        self.assertIn(": requires :: [[effort]]", body)
        self.assertIn(": participants :: [[reader]], [[writer]]", body)

    def test_tree_manifest_names_addresses(self):
        manifest = self.scrolls[wbcore.TREE_COORD]
        self.assertIn(f"fragment @{EXPECTED_COORDS['i.bonsai']} i.bonsai",
                      manifest)
        self.assertIn(f"fragment @{EXPECTED_COORDS['i.read']} i.read",
                      manifest)
        self.assertIn(f"- @{EXPECTED_COORDS['learn']} learn", manifest)
        self.assertIn(
            f"    - @{EXPECTED_COORDS['4-levels-of-reading']} "
            "4-levels-of-reading", manifest)
        # the outline no longer lives in the index scroll itself
        self.assertNotIn("[[learn]]", self.scrolls[EXPECTED_COORDS["i.bonsai"]])
        self.assertNotIn(f"[[@{EXPECTED_COORDS['learn']}]]",
                         self.scrolls[EXPECTED_COORDS["i.bonsai"]])

    def test_derived_scrolls(self):
        index = self.scrolls[wbcore.INDEX_COORD]
        self.assertIn(
            f"active-reading | active reading | entry | {ACTIVE} | "
            "entries/active-reading.md", index)
        caudex = self.scrolls[wbcore.CAUDEX_COORD]
        self.assertIn(f"edge @{ACTIVE} attr requires zombie:effort", caudex)
        self.assertIn(f"edge @{READ} link - @{ACTIVE}", caudex)
        self.assertIn(f"edge @{ACTIVE} attr tag @{READ}", caudex)

    def test_roundtrip_md_phext_md_byte_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "exported"
            wbcore.phext_to_garden(self.data, out)
            src_files = sorted(
                p.relative_to(FIXTURE).as_posix()
                for p in FIXTURE.rglob("*.md"))
            out_files = sorted(
                p.relative_to(out).as_posix() for p in out.rglob("*.md"))
            self.assertEqual(src_files, out_files)
            for rel in src_files:
                self.assertEqual((FIXTURE / rel).read_bytes(),
                                 (out / rel).read_bytes(), rel)

    def test_roundtrip_phext_md_phext_byte_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "exported"
            wbcore.phext_to_garden(self.data, out)
            data2, _ = wbcore.garden_to_phext(out)
            self.assertEqual(self.data, data2)


class TestTend(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.phext_path = str(Path(self.tmp) / "garden.phext")
        data, _ = wbcore.garden_to_phext(FIXTURE)
        Path(self.phext_path).write_bytes(data)

    def test_check_on_fixture(self):
        r = run_tool("tend.py", "check", self.phext_path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = r.stdout
        self.assertIn("ERRORS (0)", out)
        for zombie in ("effort", "reader", "writer", "question", "answer"):
            self.assertIn(f"zombie wikiref [[{zombie}]]", out)
        self.assertIn("orphan scroll @" + EXPECTED_COORDS["inspectional-reading"],
                      out)
        self.assertIn("isolate scroll @" + EXPECTED_COORDS["inspectional-reading"],
                      out)
        self.assertIn("derived indexes: fresh", out)

    def test_check_detects_tree_entry_naming_missing_scroll(self):
        data = Path(self.phext_path).read_bytes()
        scrolls = wbcore.explode(data)
        del scrolls[ACTIVE]  # the tree (and index) still name it
        Path(self.phext_path).write_bytes(wbcore.implode(scrolls))
        r = run_tool("tend.py", "check", self.phext_path)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(f"tree entry names missing scroll @{ACTIVE}", r.stdout)

    def test_build_repairs_stale_derived_scrolls(self):
        data = Path(self.phext_path).read_bytes()
        scrolls = wbcore.explode(data)
        scrolls[wbcore.CAUDEX_COORD] = "# caudex -- hand-edited, wrong\n"
        Path(self.phext_path).write_bytes(wbcore.implode(scrolls))
        r = run_tool("tend.py", "check", self.phext_path)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("stale", r.stdout)
        r = run_tool("tend.py", "build", self.phext_path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run_tool("tend.py", "check", self.phext_path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("derived indexes: fresh", r.stdout)

    def test_cli_convert_roundtrip(self):
        out_phext = str(Path(self.tmp) / "cli.phext")
        r = run_tool("convert.py", "to-phext", str(FIXTURE), out_phext)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out_dir = Path(self.tmp) / "cli-garden"
        r = run_tool("convert.py", "to-markdown", out_phext, str(out_dir))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for p in FIXTURE.rglob("*.md"):
            rel = p.relative_to(FIXTURE)
            self.assertEqual(p.read_bytes(), (out_dir / rel).read_bytes(),
                             str(rel))


if __name__ == "__main__":
    unittest.main()
