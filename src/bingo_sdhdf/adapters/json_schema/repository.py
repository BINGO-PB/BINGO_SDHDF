"""src/bingo_sdhdf/adapters/json_schema/repository.py

JSON-file-backed :class:`~bingo_sdhdf.ports.schema_repository.SchemaRepositoryPort`.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import json
from pathlib import Path

from bingo_sdhdf.domain.schema_model import SdhdfSchema

DEFAULT_SCHEMAS_DIR = Path(__file__).resolve().parents[4] / "schemas"


class JsonSchemaRepository:
    """Loads :class:`SdhdfSchema` instances from ``*.json`` files in a
    directory, keyed by the ``version`` field inside each file.

    Files are read lazily on first ``get()`` and cached in memory.
    """

    def __init__(self, schemas_dir: Path | str = DEFAULT_SCHEMAS_DIR) -> None:
        self._schemas_dir = Path(schemas_dir)
        self._cache: dict[str, SdhdfSchema] = {}
        self._index: dict[str, Path] | None = None

    def _build_index(self) -> dict[str, Path]:
        index: dict[str, Path] = {}
        for path in sorted(self._schemas_dir.glob("*.json")):
            data = json.loads(path.read_text())
            version = data.get("version")
            if version:
                index[version] = path
        return index

    def _ensure_index(self) -> dict[str, Path]:
        if self._index is None:
            self._index = self._build_index()
        return self._index

    def get(self, version: str) -> SdhdfSchema:
        if version in self._cache:
            return self._cache[version]
        index = self._ensure_index()
        try:
            path = index[version]
        except KeyError as exc:
            raise KeyError(
                f"No SDHDF schema registered for version {version!r} in "
                f"{self._schemas_dir}. Available: {sorted(index)}"
            ) from exc
        schema = SdhdfSchema.model_validate_json(path.read_text())
        self._cache[version] = schema
        return schema

    def available_versions(self) -> tuple[str, ...]:
        return tuple(sorted(self._ensure_index()))
