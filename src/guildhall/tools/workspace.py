"""A sandboxed workspace directory that members write artifacts into.

All paths are confined to the workspace root; attempts to escape it (via ``..``
or absolute paths) raise, so a misbehaving member can never write outside its
run directory.
"""

from __future__ import annotations

from pathlib import Path


class Workspace:
    """A single run's on-disk output area."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, relative: str) -> Path:
        target = (self.root / relative).resolve()
        if self.root not in target.parents and target != self.root:
            raise ValueError(f"path escapes workspace: {relative!r}")
        return target

    def write(self, relative: str, content: str) -> Path:
        """Write ``content`` to ``relative`` inside the workspace and return the path."""
        target = self._resolve(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def read(self, relative: str) -> str:
        return self._resolve(relative).read_text(encoding="utf-8")

    def exists(self, relative: str) -> bool:
        return self._resolve(relative).exists()

    def list_files(self) -> list[str]:
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file())
