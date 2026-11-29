"""Locate and validate a Silent Hill: The Arcade (PC) installation.

Silent Wii never ships or downloads game data: every converter reads from a copy of the game supplied by
the user. This module finds that copy, tells which build it is, and resolves paths inside it without caring
about letter case (the game was made for Windows, where "Env.dds" and "env.dds" are the same file, but the
converter also has to work on Linux and macOS).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

EXE_NAME = "KSHG.exe"
DATA_DIR = "Data"

# Builds the converter has been tested with, keyed by the SHA-256 of KSHG.exe.
# The hash indentifies the file without including anything from it on the Repo
KNOWN_BUILDS: dict[str, str] = {
    "9b8a6c1bf81f9d690e2bedb94e3ab2844313a83758923c22704da3241e492995": "PC build (KSHG.exe, 3,022,848 bytes)",
}


class GameNotFoundError(Exception):
    """The selected folder does not have the game installed."""


@dataclass(frozen=True)
class Requirement:
    """A file or folder a conversion step needs, relative to the install root ("/"-separated)."""

    path: str
    kind: Literal["file", "dir"] = "file"

    def __str__(self) -> str:
        # How it shows up in the messages: folders get a trailing "/" ("Data/geo/"), files don't get the "/".
        return self.path + ("/" if self.kind == "dir" else "")


@dataclass
class GameInstall:
    """A game installation on disk. Create it with GameInstall.locate(...)."""

    root: Path
    # Cache of folder listings: {folder: {lowercase name: real name}}. Listing a folder is slow on a big
    # install (Data/eng alone has 2,600 files), so each folder is read from disk only once.
    _listings: dict[Path, dict[str, str]] = field(default_factory=dict, repr=False)
    # SHA-256 of KSHG.exe, computed the first time it is needed.
    _exe_sha256: str | None = field(default=None, repr=False)

    @classmethod
    def locate(cls, path: str | Path) -> GameInstall:
        """Find the installation from its root folder, its Data folder or the path of KSHG.exe."""
        given = Path(path).expanduser()  # expanduser turns "~" into the user's home folder
        if not given.exists():
            raise GameNotFoundError(f"{given} does not exist")
        # Users point at different things: the game folder, the Data folder inside it, or the exe itself.
        # In the last two cases the install root is the parent, so try the path itself and then its parent.
        for candidate in (given, given.parent):
            if not candidate.is_dir():
                continue
            install = cls(candidate.resolve())  # resolve() makes the path clean
            exe, data = install.find(EXE_NAME), install.find(DATA_DIR)
            if exe is not None and exe.is_file() and data is not None and data.is_dir():
                return install
        raise GameNotFoundError(f"no {EXE_NAME} with a {DATA_DIR} folder next to it was found at {given}")

    def find(self, relpath: str) -> Path | None:
        """Resolve a "/"-separated path inside the install, ignoring letter case. None if it is missing."""
        current = self.root
        # Walk one level at a time: "Data/PostEffect/Env.dds" -> "Data", "PostEffect", "Env.dds".
        for part in relpath.replace("\\", "/").split("/"):
            if part in ("", "."):
                continue  # tolerate "Data//geo" and "./Data"
            real = self._listing(current).get(part.lower())
            if real is None:
                return None
            current = current / real  # keep the spelling that is really on disk
        return current

    def path(self, relpath: str) -> Path:
        """Like find(), but raises FileNotFoundError when the path is missing."""
        found = self.find(relpath)
        if found is None:
            raise FileNotFoundError(f"{relpath} not found in the game folder {self.root}")
        return found

    def has(self, req: Requirement) -> bool:
        """True if the requirement exists and is the right kind (a file where a file is expected...)."""
        found = self.find(req.path)
        return found is not None and (found.is_dir() if req.kind == "dir" else found.is_file())

    def missing(self, reqs: Iterable[Requirement]) -> list[Requirement]:
        """The requirements that are not present, in the given order."""
        return [r for r in reqs if not self.has(r)]

    def _listing(self, folder: Path) -> dict[str, str]:
        """{lowercase name: real name} for the entries of a folder (empty if it cannot be read)."""
        listing = self._listings.get(folder)
        if listing is None:
            try:
                listing = {entry.name.lower(): entry.name for entry in folder.iterdir()}
            except (FileNotFoundError, NotADirectoryError, PermissionError):
                listing = {}
            self._listings[folder] = listing
        return listing

    @property
    def exe(self) -> Path:
        return self.path(EXE_NAME)

    def exe_sha256(self) -> str:
        """SHA-256 of KSHG.exe as 64 hex characters (computed once, then cached)."""
        if self._exe_sha256 is None:
            digest = hashlib.sha256()
            with self.exe.open("rb") as f:
                # Read in 1 MB chunks instead of all at once: works the same for a file of any size.
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    digest.update(chunk)
            self._exe_sha256 = digest.hexdigest()
            return self._exe_sha256

    def build_name(self) -> str | None:
        """Name of a known build, or None if this KSHG.exe was never tested."""
        return KNOWN_BUILDS.get(self.exe_sha256())
