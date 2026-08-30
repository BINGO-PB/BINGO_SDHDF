"""src/bingo_sdhdf/application/validate.py

Schema validation of SDHDF files.

Compares a file's content tree (:class:`~bingo_sdhdf.domain.data_model.SdhdfDocument`)
against a structural schema and produces an actionable
:class:`ValidationReport` of errors and warnings: unexpected/missing groups and
datasets, ``SDHDF_CLASS`` mismatches, table-field mismatches and out-of-range
enumerated values (the SDHDF ``"None"`` no-value marker is not a violation).

Dataset payloads are only touched to read table rows for enum checks — large
waterfalls are never loaded.

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from bingo_sdhdf.domain.data_model import (
    DatasetNode,
    GroupNode,
    LazyDataset,
    SdhdfDocument,
)
from bingo_sdhdf.domain.schema_model import DatasetSchema, GroupSchema, SdhdfSchema
from bingo_sdhdf.ports.schema_repository import SchemaRepositoryPort
from bingo_sdhdf.ports.storage import StorageReaderPort

_ERROR = "error"
_WARNING = "warning"
# SDHDF's "no value" marker and empty strings are treated as unset, not as
# enum violations.
_NO_VALUE = ("None", "")

__all__ = ["ValidationIssue", "ValidationReport", "validate_document", "validate_sdhdf"]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    severity: str
    path: str
    message: str


@dataclass(frozen=True)
class ValidationReport:
    """The set of findings for one file, plus convenience accessors."""

    issues: tuple[ValidationIssue, ...] = ()

    @property
    def ok(self) -> bool:
        return not any(issue.severity == _ERROR for issue in self.issues)

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == _ERROR)

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.severity == _WARNING)


def validate_sdhdf(
    path: str | Path,
    *,
    version: str,
    schema_repository: SchemaRepositoryPort,
    reader: StorageReaderPort,
) -> ValidationReport:
    """Validate the SDHDF file at ``path`` against ``version``'s schema."""
    schema = schema_repository.get(version)
    document = reader.read(path, lazy=True)
    return validate_document(document, schema)


def validate_document(document: SdhdfDocument, schema: SdhdfSchema) -> ValidationReport:
    issues: list[ValidationIssue] = []
    _validate_group(document.root, schema.root, issues, path="/")
    return ValidationReport(tuple(issues))


def _validate_group(
    node: GroupNode, schema_group: GroupSchema, issues: list[ValidationIssue], path: str
) -> None:
    if node.sdhdf_class != schema_group.sdhdf_class:
        issues.append(
            ValidationIssue(
                _ERROR,
                path,
                f"sdhdf_class is {node.sdhdf_class!r}, expected {schema_group.sdhdf_class!r}",
            )
        )

    for name, actual_child in node.groups.items():
        group_match = _find_schema_group(name, schema_group)
        if group_match is None:
            issues.append(ValidationIssue(_WARNING, f"{path}/{name}", "unexpected group"))
        else:
            _validate_group(actual_child, group_match, issues, f"{path}/{name}")

    for key, schema_child in schema_group.groups.items():
        if schema_child.repeatable:
            if not any(_matches(schema_child, key, name) for name in node.groups):
                issues.append(
                    ValidationIssue(_ERROR, path, f"missing instances of repeatable group {key!r}")
                )
        elif key not in node.groups:
            issues.append(ValidationIssue(_ERROR, path, f"missing group {key!r}"))

    for name, dataset in node.datasets.items():
        dataset_match = schema_group.datasets.get(name)
        if dataset_match is None:
            issues.append(ValidationIssue(_WARNING, f"{path}/{name}", "unexpected dataset"))
        else:
            _validate_dataset(dataset, dataset_match, issues, f"{path}/{name}")

    for key in schema_group.datasets:
        if key not in node.datasets:
            issues.append(ValidationIssue(_ERROR, path, f"missing dataset {key!r}"))


def _validate_dataset(
    node: DatasetNode, schema_dataset: DatasetSchema, issues: list[ValidationIssue], path: str
) -> None:
    if node.sdhdf_class != schema_dataset.sdhdf_class:
        issues.append(
            ValidationIssue(
                _ERROR,
                path,
                f"sdhdf_class is {node.sdhdf_class!r}, expected {schema_dataset.sdhdf_class!r}",
            )
        )

    if schema_dataset.fields is None:
        if node.fields is not None:
            issues.append(ValidationIssue(_ERROR, path, "expected a data array, found a table"))
        return

    if node.fields is None:
        issues.append(ValidationIssue(_ERROR, path, "expected a table, found a data array"))
        return

    schema_names = {field.name for field in schema_dataset.fields}
    node_names = {field.name for field in node.fields}
    for name in sorted(schema_names - node_names):
        issues.append(ValidationIssue(_ERROR, path, f"missing table field {name!r}"))
    for name in sorted(node_names - schema_names):
        issues.append(ValidationIssue(_WARNING, path, f"unexpected table field {name!r}"))

    _validate_enum_values(node, schema_dataset, issues, path)


def _validate_enum_values(
    node: DatasetNode, schema_dataset: DatasetSchema, issues: list[ValidationIssue], path: str
) -> None:
    data = _materialize(node.data)
    if data is None:
        return
    fields = schema_dataset.fields
    dtype_names = data.dtype.names
    if fields is None or dtype_names is None:
        return
    for field in fields:
        if not field.values or field.name not in dtype_names:
            continue
        for raw in data[field.name]:
            value = _decode_value(raw)
            if value in _NO_VALUE:
                continue
            if value not in field.values:
                issues.append(
                    ValidationIssue(
                        _ERROR,
                        path,
                        f"field {field.name!r} value {value!r} not in {field.values}",
                    )
                )


def _find_schema_group(name: str, schema_group: GroupSchema) -> GroupSchema | None:
    for key, child in schema_group.groups.items():
        if _matches(child, key, name):
            return child
    return None


def _matches(schema_group: GroupSchema, key: str, name: str) -> bool:
    if schema_group.repeatable and schema_group.name_pattern:
        return re.fullmatch(schema_group.name_pattern, name) is not None
    return key == name


def _materialize(data: np.ndarray | LazyDataset | None) -> np.ndarray | None:
    if isinstance(data, LazyDataset):
        return data.load()
    return data


def _decode_value(value: object) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)
