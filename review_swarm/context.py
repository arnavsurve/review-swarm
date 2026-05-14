from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ContextBundle:
    workspace: Path
    title: str
    files: tuple[str, ...] = field(default_factory=tuple)
    trees: tuple[str, ...] = field(default_factory=tuple)
    extra_text: tuple[str, ...] = field(default_factory=tuple)

    def render(self) -> str:
        chunks = [self.title.strip()]
        for path in self.files:
            chunks.append(render_file(self.workspace, path))
        for path in self.trees:
            chunks.append(render_tree(self.workspace, path))
        for text in self.extra_text:
            if text.strip():
                chunks.append(text.strip())
        return "\n\n".join(chunks).strip() + "\n"


def render_file(workspace: Path, path: str) -> str:
    target = (workspace / path).resolve()
    if not _is_inside(target, workspace.resolve()):
        return f"## File: {path}\n\n[MISSING OR OUTSIDE WORKSPACE]\n"
    if not target.exists():
        return f"## File: {path}\n\n[MISSING]\n"
    if target.is_dir():
        return f"## File: {path}\n\n[IS A DIRECTORY]\n"
    suffix = target.suffix.lstrip(".") or "text"
    try:
        body = target.read_text(errors="replace")
    except OSError as exc:
        body = f"[READ ERROR: {exc}]"
    return f"## File: {path}\n\n```{suffix}\n{body}\n```"


def render_tree(workspace: Path, path: str) -> str:
    root = (workspace / path).resolve()
    if not _is_inside(root, workspace.resolve()):
        return f"## Tree: {path}\n\n[MISSING OR OUTSIDE WORKSPACE]\n"
    if not root.exists():
        return f"## Tree: {path}\n\n[MISSING]\n"
    if not root.is_dir():
        return f"## Tree: {path}\n\n[NOT A DIRECTORY]\n"
    rows = []
    for child in sorted(root.rglob("*")):
        if child.is_file():
            rel = child.relative_to(workspace.resolve())
            rows.append(f"{rel}\t{child.stat().st_size} bytes")
    listing = "\n".join(rows) if rows else "[EMPTY]"
    return f"## Tree: {path}\n\n```text\n{listing}\n```"


def _is_inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False
