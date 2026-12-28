"""docs/demo is what the current code writes, so nobody reads an old example."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from pypdf import PdfReader


def _build(root: Path, target: Path) -> None:
    spec = importlib.util.spec_from_file_location("make_demo", root / "scripts/make_demo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.build(target)


def _content(file: Path) -> str:
    if file.suffix == ".pdf":  # the bytes change with the version of reportlab
        return "\n".join(page.extract_text() for page in PdfReader(file).pages)
    # The page says where the drafts are, and Windows writes that folder with its own bar.
    return file.read_text(encoding="utf-8").replace("demo\\", "demo/")


def test_the_demo_is_up_to_date(root, tmp_path):
    kept, fresh = root / "docs/demo", tmp_path / "demo"
    _build(root, fresh)
    names = {f.relative_to(fresh) for f in fresh.rglob("*") if f.is_file()}
    assert names == {f.relative_to(kept) for f in kept.rglob("*") if f.is_file()}
    old = [str(n) for n in sorted(names) if _content(fresh / n) != _content(kept / n)]
    assert not old, f"run `python scripts/make_demo.py`: {old}"
