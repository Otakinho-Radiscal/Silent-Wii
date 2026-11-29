"""Test fixtures. Tests never use real game files: they build a fake install with placeholder contents."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def fake_game(tmp_path: Path) -> Path:
     """A minimal fake install: KSHG.exe plus a Data folder with mixed-case names, like the real one."""
     root = tmp_path / 'Silent Hill The Arcade'
     (root / 'Data' / 'PostEffect').mkdir(parents=True) # parents=True also creates "Silent Hill The Arcade" and "Data"
     (root / "KSHG.exe").write_bytes(b"not the real exe")
     (root / "KSHG.exe").write_bytes(b"not the real exe")
     (root / "Data" / "PostEffect" / "Env.dds").write_bytes(b"dds")
     (root / "Data" / "pp").mkdir()
     return root