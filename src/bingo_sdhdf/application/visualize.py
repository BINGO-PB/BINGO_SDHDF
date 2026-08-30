"""src/bingo_sdhdf/application/visualize.py

Hierarchical text rendering of an SDHDF content tree.

Renders groups and datasets with their ``SDHDF_CLASS``, dtype, shape,
dimension labels and field counts from node metadata only — dataset payloads
are never loaded, so this is cheap even for large files.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode, SdhdfDocument
from bingo_sdhdf.ports.storage import StorageReaderPort

__all__ = ["render_tree", "visualize_sdhdf"]


def render_tree(document: SdhdfDocument) -> str:
    """Render the document's content tree as text."""
    lines: list[str] = []
    _render_group(document.root, "", lines)
    return "\n".join(lines)


def visualize_sdhdf(path: str | Path, *, reader: StorageReaderPort) -> str:
    """Read ``path`` (lazily) and render its content tree."""
    return render_tree(reader.read(path, lazy=True))


def _render_group(node: GroupNode, indent: str, lines: list[str]) -> None:
    label = "/" if node.name in ("", "/") else node.name
    line = f"{indent}{label}  [{node.sdhdf_class}]"
    if node.description:
        line += f"  — {node.description}"
    lines.append(line)
    for name in sorted(node.groups):
        _render_group(node.groups[name], indent + "  ", lines)
    for name in sorted(node.datasets):
        _render_dataset(node.datasets[name], indent + "  ", lines)


def _render_dataset(node: DatasetNode, indent: str, lines: list[str]) -> None:
    meta = [node.sdhdf_class]
    if node.fields is not None:
        meta.append(f"fields={len(node.fields)}")
    if node.dtype:
        meta.append(node.dtype)
    if node.shape:
        meta.append(f"shape={node.shape}")
    if node.dimension_labels:
        meta.append(f"labels={list(node.dimension_labels)}")
    line = f"{indent}{node.name}  [{', '.join(meta)}]"
    if node.description:
        line += f"  — {node.description}"
    lines.append(line)
