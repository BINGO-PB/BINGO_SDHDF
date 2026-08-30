"""tests/unit/test_ports.py

Contract tests for the hexagonal port protocols: minimal fake implementations
must be accepted anywhere the port type is required (dependency injection
works), keeping the application layer decoupled from concrete adapters.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.application.sdhdf import read_sdhdf, write_sdhdf
from bingo_sdhdf.application.visualize import visualize_sdhdf
from bingo_sdhdf.domain.data_model import DatasetNode, GroupNode, SdhdfDocument
from bingo_sdhdf.domain.schema_model import GroupSchema, SdhdfSchema
from bingo_sdhdf.ports.history import HistoryRecorderPort


class FakeSchemaRepository:
    """A trivial :class:`SchemaRepositoryPort` serving one schema."""

    def __init__(self, schema: SdhdfSchema) -> None:
        self._schema = schema

    def get(self, version: str) -> SdhdfSchema:
        if version != self._schema.version:
            raise KeyError(version)
        return self._schema

    def available_versions(self) -> tuple[str, ...]:
        return (self._schema.version,)


class FakeStorageReader:
    """A :class:`StorageReaderPort` that returns a fixed document."""

    def __init__(self, document: SdhdfDocument) -> None:
        self._document = document

    def read(self, path: str | Path, *, lazy: bool = True) -> SdhdfDocument:
        assert path
        assert lazy
        return self._document


class FakeStorageWriter:
    """A :class:`StorageWriterPort` that records the document it receives."""

    def __init__(self) -> None:
        self.written: SdhdfDocument | None = None
        self.target: str | Path | None = None

    def write(self, document: SdhdfDocument, path: str | Path) -> None:
        self.written = document
        self.target = path


class FakeHistoryRecorder:
    """A :class:`HistoryRecorderPort` that records calls."""

    def __init__(self) -> None:
        self.calls: list[dict[str, str | None]] = []

    def record_history(
        self,
        *,
        process: str,
        description: str | None = None,
        arguments: str | None = None,
        host: str | None = None,
        log: str | None = None,
        date: str | None = None,
    ) -> None:
        self.calls.append(
            {
                "process": process,
                "description": description,
                "arguments": arguments,
                "host": host,
                "log": log,
                "date": date,
            }
        )

    def record_software_version(
        self,
        *,
        process: str,
        software: str,
        description: str | None = None,
        version: str | None = None,
    ) -> None:
        self.calls.append(
            {
                "process": process,
                "software": software,
                "description": description,
                "version": version,
            }
        )


def _minimal_schema() -> SdhdfSchema:
    """A tiny self-contained schema (no file I/O)."""
    return SdhdfSchema(
        version="test-1.0",
        header_definition="SDHDF",
        file_format="HDF5",
        file_format_version="4.0",
        root=GroupSchema(
            name="root",
            sdhdf_class="sdhdf_file",
            description="test root",
            groups={
                "metadata": GroupSchema(
                    name="metadata",
                    sdhdf_class="sdhdf_metadata",
                    description="metadata",
                )
            },
        ),
    )


def test_fake_schema_repository_satisfies_builder() -> None:
    repository = FakeSchemaRepository(_minimal_schema())
    builder = SdhdfBuilder(repository, "test-1.0")
    assert builder.document.version == "test-1.0"
    assert isinstance(builder.document.find("metadata"), GroupNode)


def test_fake_schema_repository_missing_version_raises() -> None:
    repository = FakeSchemaRepository(_minimal_schema())
    try:
        SdhdfBuilder(repository, "nope")
    except KeyError:
        pass
    else:
        raise AssertionError("expected KeyError for unknown version")


def test_fake_reader_satisfies_visualize() -> None:
    document = SdhdfDocument(
        version="test-1.0",
        root=GroupNode(name="/", sdhdf_class="sdhdf_file", description="root"),
    )
    reader = FakeStorageReader(document)
    text = visualize_sdhdf(Path("ignored.hdf"), reader=reader)
    assert "/  [sdhdf_file]" in text


def test_fake_reader_satisfies_read_use_case() -> None:
    document = SdhdfDocument(
        version="test-1.0",
        root=GroupNode(name="/", sdhdf_class="sdhdf_file", description="root"),
    )
    reader = FakeStorageReader(document)
    result = read_sdhdf(Path("ignored.hdf"), reader=reader, lazy=True)
    assert result is document


def test_fake_writer_captures_document() -> None:
    writer = FakeStorageWriter()
    document = SdhdfDocument(
        version="test-1.0",
        root=GroupNode(name="/", sdhdf_class="sdhdf_file", description="root"),
    )
    write_sdhdf(document, Path("out.hdf"), writer=writer)
    assert writer.written is document
    assert writer.target == Path("out.hdf")


def test_fake_history_recorder_satisfies_protocol_shape() -> None:
    recorder: HistoryRecorderPort = FakeHistoryRecorder()
    recorder.record_history(process="acquire", host="bingo-01")
    recorder.record_software_version(process="acquire", software="bingo-sdhdf")
    assert recorder.calls[0]["host"] == "bingo-01"  # type: ignore[attr-defined]
    assert recorder.calls[1]["software"] == "bingo-sdhdf"  # type: ignore[attr-defined]


def test_fake_reader_lazy_payload_stays_lazy() -> None:
    payload = np.zeros(4)
    root = GroupNode(name="/", sdhdf_class="sdhdf_file", description="root")
    root.datasets["data"] = DatasetNode(
        name="data", sdhdf_class="sdhdf_waterfall", dtype="float32", data=payload
    )
    reader = FakeStorageReader(SdhdfDocument(version="test-1.0", root=root))
    result = read_sdhdf(Path("ignored.hdf"), reader=reader, lazy=True)
    data = result.find("data")
    assert isinstance(data, DatasetNode)
    np.testing.assert_array_equal(data.data, payload)
