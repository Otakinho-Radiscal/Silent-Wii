from __future__ import annotations

from pathlib import Path

from silentwii.gamefiles import GameInstall, Requirement
from silentwii.pipeline import Context, OutputLayout, Step, run_steps

def _ctx(fake_game: Path, tmp_path: Path) -> Context:
     # Helper, not a test (no "test_" prefix): the fake game plus a temporary output folder.
     return Context(GameInstall.locate(fake_game), OutputLayout(tmp_path / "out"))
 
def test_steps_run_in_order_and_stop_on_failure(fake_game: Path, tmp_path: Path) -> None:
    ran: list[str] = []

    # Fake steps: small functions defined inside the test. They can use "ran" from the test around them.
    def ok(ctx: Context) -> None:
        ran.append('ok')
        (ctx.out.sd / 'a.bin').write_bytes(b'x')
        
    def boom(_: Context) -> None:
        raise ValueError('bad data')

    steps = [
        Step("pending", "not ported", ()),  # no run: reported as pending
        Step("ok", "works", (Requirement("Data/pp", "dir"),), ok),  # fake_game has Data/pp
        Step("boom", "fails", (), boom),  # raises: the pipeline stops here
        Step("after", "never reached", (), ok),

    ]
    results = run_steps(_ctx(fake_game, tmp_path), steps)
    assert [r.status for r in results] == ["pending", "done", "failed"]
    assert ran == ["ok"]  # "after" never ran
    assert results[2].detail == "bad data"
    assert (tmp_path / "out" / "sd" / "shwii" / "a.bin").exists()
    assert (tmp_path / "out" / "generated").is_dir()


def test_missing_files_stop_unless_keep_going(fake_game: Path, tmp_path: Path) -> None:
    steps = [
        Step("needs-geo", "x", (Requirement("Data/geo", "dir"),), lambda ctx: None),  # fake_game has no Data/geo
        Step("ok", "y", (), lambda ctx: None),
    ]
    (result,) = run_steps(_ctx(fake_game, tmp_path), steps)
    assert result.status == "missing-files"
    assert "Data/geo/" in result.detail

    results = run_steps(_ctx(fake_game, tmp_path), steps, keep_going=True)
    assert [r.status for r in results] == ["missing-files", "done"]