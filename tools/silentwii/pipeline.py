"""The conversion pipeline: an ordered list of steps that turn the user's game files into Silent Wii data.

Each step reads from a GameInstall and writes into an OutputLayout:

* <out>/sd/shwii/   files copied to the SD card (stages, characters, effects...), read by the .dol at runtime;
* <out>/generated/  C headers and blobs compiled into the .dol (tables, fonts, HUD art...).

Nothing here knows about a specific game format; the steps themselves live in silentwii.convert.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .gamefiles import GameInstall, Requirement

log = logging.getLogger(__name__)

# Folder name the Wii program reads its data from (SD:/shwii).
SD_FOLDER = "shwii"


@dataclass(frozen=True)
class OutputLayout:
    """Where the outputs of a conversion go."""

    root: Path

    @property
    def sd(self) -> Path:
        """Contents of SD:/shwii."""
        return self.root / "sd" / SD_FOLDER

    @property
    def generated(self) -> Path:
        """Headers and blobs for the build (the Makefile will point here)."""
        return self.root / "generated"

    def prepare(self) -> None:
        """Create both folders (no error if they already exist)."""
        self.sd.mkdir(parents=True, exist_ok=True)
        self.generated.mkdir(parents=True, exist_ok=True)


@dataclass
class Context:
    """Everything a step receives when it runs."""

    game: GameInstall
    out: OutputLayout


@dataclass(frozen=True)
class Step:
    """One unit of conversion. run is None while the step has not been ported to this package yet."""

    name: str
    summary: str
    requires: tuple[Requirement, ...]
    run: Callable[[Context], None] | None = None

    @property
    def implemented(self) -> bool:
        return self.run is not None


# What happened to a step: ran fine, not ported yet, game files missing, or raised an error.
StepStatus = Literal["done", "pending", "missing-files", "failed"]


@dataclass(frozen=True)
class StepResult:
    """The outcome of one step, for the summary at the end of a conversion."""

    step: Step
    status: StepStatus
    seconds: float = 0.0
    detail: str = ""


def run_steps(ctx: Context, steps: Iterable[Step], *, keep_going: bool = False) -> list[StepResult]:
    """Run steps in order. Stops at the first error unless keep_going; pending steps are reported, not run."""
    results: list[StepResult] = []
    ctx.out.prepare()
    for step in steps:
        # 1. Not ported yet: just report it and move on.
        if not step.implemented:
            log.info("%-12s pending (not ported yet)", step.name)
            results.append(StepResult(step, "pending"))
            continue

        # 2. Check the game files before starting, so a missing file never fails halfway through a step.
        missing = ctx.game.missing(step.requires)
        if missing:
            detail = "missing " + ", ".join(str(m) for m in missing)
            log.error("%-12s %s", step.name, detail)
            results.append(StepResult(step, "missing-files", detail=detail))
            if not keep_going:
                break
            continue

        # 3. Run it and time it.
        log.info("%-12s %s...", step.name, step.summary)
        t0 = time.perf_counter()
        try:
            assert step.run is not None  # for the type checker: "implemented" already guarantees it
            step.run(ctx)
        except Exception as exc:
            # The full traceback only shows with -v (debug); normally a one-line error is enough.
            log.debug("%s failed", step.name, exc_info=True)
            log.error("%-12s failed: %s", step.name, exc)
            results.append(StepResult(step, "failed", time.perf_counter() - t0, str(exc)))
            if not keep_going:
                break
            continue
        results.append(StepResult(step, "done", time.perf_counter() - t0))
    return results
