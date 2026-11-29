from __future__ import annotations

from pathlib import Path

import pytest

from silentwii.gamefiles import GameInstall, GameNotFoundError, Requirement


# parametrize runs this test 3 times, once for each value of "sub"
@pytest.mark.parametrize("sub", ["", "Data", "KSHG.exe"])
def test_locate_from_root_data_or_exe(fake_game: Path, sub: str) -> None:
    game = GameInstall.locate(fake_game / sub if sub else fake_game)
    assert game.root == fake_game.resolve()


def test_locate_rejects_other_folders(tmp_path: Path) -> None:
    (tmp_path / "Data").mkdir()  # a Data folder but no KSHG.exe: not a game
    with pytest.raises(GameNotFoundError):  # the test passes only if this error is raised inside the block
        GameInstall.locate(tmp_path)
    with pytest.raises(GameNotFoundError):
        GameInstall.locate(tmp_path / "nope")


def test_find_ignores_case(fake_game: Path) -> None:
    game = GameInstall.locate(fake_game)
    found = game.find("data/posteffect/ENV.DDS")
    assert found == fake_game.resolve() / "Data" / "PostEffect" / "Env.dds"
    assert game.find("Data/PostEffect/volume.dds") is None
    with pytest.raises(FileNotFoundError):
        game.path("Data/missing.bin")


def test_missing_checks_kind(fake_game: Path) -> None:
    game = GameInstall.locate(fake_game)
    reqs = [
        Requirement("Data/pp", "dir"),  # exists and is a folder: ok
        Requirement("Data/pp"),  # exists, but is a folder where a file is expected: missing
        Requirement("Data/geo", "dir"),  # does not exist: missing
        Requirement("KSHG.exe"),  # exists and is a file: ok
    ]
    assert game.missing(reqs) == [Requirement("Data/pp"), Requirement("Data/geo", "dir")]


def test_unknown_build(fake_game: Path) -> None:
    game = GameInstall.locate(fake_game)
    assert len(game.exe_sha256()) == 64
    assert game.build_name() is None  # the fake exe is not a known build
