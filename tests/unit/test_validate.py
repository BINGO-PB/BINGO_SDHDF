"""tests/unit/test_validate.py

Unit tests for schema validation of SDHDF documents (no file I/O).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.application.validate import (
    ValidationIssue,
    ValidationReport,
    validate_document,
)
from bingo_sdhdf.domain.schema_model import SdhdfSchema


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


@pytest.fixture
def schema(repository: JsonSchemaRepository) -> SdhdfSchema:
    return repository.get("bingo-1.0")


@pytest.fixture
def valid_document(repository: JsonSchemaRepository):
    builder = SdhdfBuilder(repository, "bingo-1.0")
    builder.fill_defaults()
    return builder.document


def test_report_accessors() -> None:
    report = ValidationReport(
        issues=(
            ValidationIssue("error", "/a", "boom"),
            ValidationIssue("warning", "/b", "heads up"),
        )
    )
    assert report.ok is False
    assert len(report.errors) == 1
    assert len(report.warnings) == 1
    assert ValidationReport().ok is True


def test_valid_document_is_clean(valid_document, schema: SdhdfSchema) -> None:
    report = validate_document(valid_document, schema)
    assert report.ok, report.errors
    assert report.issues == ()


def test_missing_non_repeatable_group_is_error(valid_document, schema: SdhdfSchema) -> None:
    del valid_document.root.groups["configuration"]
    report = validate_document(valid_document, schema)
    errors = report.errors
    assert any("missing group 'configuration'" in issue.message for issue in errors)


def test_missing_repeatable_instances_is_error(valid_document, schema: SdhdfSchema) -> None:
    del valid_document.root.groups["beam_0"]
    report = validate_document(valid_document, schema)
    errors = report.errors
    assert any("repeatable group 'beam'" in issue.message for issue in errors)


def test_wrong_sdhdf_class_is_error(valid_document, schema: SdhdfSchema) -> None:
    data = valid_document.find("beam_0/band_0/astronomy_data/data")
    data.sdhdf_class = "sdhdf_foo"
    report = validate_document(valid_document, schema)
    errors = report.errors
    assert any("sdhdf_class" in issue.message for issue in errors)


def test_unexpected_dataset_is_warning(valid_document, schema: SdhdfSchema) -> None:
    from bingo_sdhdf.domain.data_model import DatasetNode

    valid_document.root.datasets["surprise"] = DatasetNode(
        name="surprise", sdhdf_class="sdhdf_table"
    )
    report = validate_document(valid_document, schema)
    assert any(issue.message == "unexpected dataset" for issue in report.warnings)


def test_enum_violation_is_error(valid_document, schema: SdhdfSchema) -> None:
    instrument = valid_document.find("configuration/instrument_configuration")
    instrument.data["MODEL"][0] = b"UNKNOWN"
    report = validate_document(valid_document, schema)
    errors = report.errors
    assert any("MODEL" in issue.message and "not in" in issue.message for issue in errors)


def test_enum_unset_marker_is_not_violation(valid_document, schema: SdhdfSchema) -> None:
    instrument = valid_document.find("configuration/instrument_configuration")
    assert instrument.data["MODEL"][0] in (b"None", b"")
    report = validate_document(valid_document, schema)
    assert not any("MODEL" in issue.message for issue in report.errors)
