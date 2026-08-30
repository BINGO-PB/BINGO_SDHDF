"""tests/unit/test_data_model.py

Unit tests for the domain data model (content tree, lazy payloads).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

import numpy as np

from bingo_sdhdf.domain.data_model import (
    DatasetNode,
    GroupNode,
    LazyDataset,
    SdhdfDocument,
    TripletAttribute,
)


def test_lazy_dataset_materializes_once() -> None:
    calls = 0

    def loader() -> np.ndarray:
        nonlocal calls
        calls += 1
        return np.zeros(4)

    lazy = LazyDataset(loader)
    first = lazy.load()
    second = lazy.load()
    assert calls == 1
    assert first is second
    np.testing.assert_array_equal(first, np.zeros(4))


def test_document_find_group() -> None:
    document = _document()
    node = document.find("beam_0/metadata")
    assert isinstance(node, GroupNode)
    assert node.sdhdf_class == "sdhdf_metadata"


def test_document_find_dataset() -> None:
    document = _document()
    node = document.find("beam_0/band_0/astronomy_data/data")
    assert isinstance(node, DatasetNode)
    assert node.sdhdf_class == "sdhdf_waterfall"


def test_document_find_missing_child_raises() -> None:
    document = _document()
    try:
        document.find("beam_0/nope")
    except KeyError as exc:
        assert "nope" in str(exc)
    else:
        raise AssertionError("expected KeyError")


def test_document_find_tolerates_empty_segments() -> None:
    document = _document()
    node = document.find("beam_0//band_0")
    assert node.sdhdf_class == "sdhdf_band"


def test_document_find_through_leaf_raises() -> None:
    document = _document()
    try:
        document.find("beam_0/band_0/astronomy_data/data/deeper")
    except KeyError as exc:
        assert "leaf" in str(exc)
    else:
        raise AssertionError("expected KeyError")


def test_build_document_unit_from_attribute() -> None:
    from bingo_sdhdf.domain.data_model import build_document
    from bingo_sdhdf.domain.schema_model import (
        AttributeSchema,
        DatasetSchema,
        GroupSchema,
        SdhdfSchema,
    )

    schema = SdhdfSchema(
        version="test-1.0",
        header_definition="SDHDF",
        file_format="HDF5",
        file_format_version="4.0",
        root=GroupSchema(
            name="root",
            sdhdf_class="sdhdf_file",
            description="root",
            datasets={
                "data": DatasetSchema(
                    name="data",
                    sdhdf_class="sdhdf_waterfall",
                    unit=None,
                    attributes={"UNIT": AttributeSchema(default="counts")},
                ),
            },
        ),
    )
    document = build_document(schema)
    node = document.find("data")
    assert node.unit == "counts"


def test_group_lookup_methods() -> None:
    document = _document()
    beam = document.root.group("beam_0")
    assert beam.group("band_0").sdhdf_class == "sdhdf_band"
    try:
        beam.group("missing")
    except KeyError:
        pass
    else:
        raise AssertionError("expected KeyError")
    try:
        beam.dataset("band_0")
    except KeyError:
        pass
    else:
        raise AssertionError("expected KeyError")


def test_triplet_attribute_round_trip_fields() -> None:
    attr = TripletAttribute(name="UNIT", description="Data unit", unit="MHz", value="counts")
    assert attr.name == "UNIT"
    assert attr.description == "Data unit"
    assert attr.unit == "MHz"
    assert attr.value == "counts"


def _document() -> SdhdfDocument:
    data = DatasetNode(
        name="data",
        sdhdf_class="sdhdf_waterfall",
        dimension_labels=("time", "None", "frequency", "bin"),
    )
    astronomy = GroupNode(name="astronomy_data", sdhdf_class="sdhdf_data", datasets={"data": data})
    band = GroupNode(name="band_0", sdhdf_class="sdhdf_band", groups={"astronomy_data": astronomy})
    metadata = GroupNode(name="metadata", sdhdf_class="sdhdf_metadata")
    beam = GroupNode(
        name="beam_0",
        sdhdf_class="sdhdf_beam",
        groups={"band_0": band, "metadata": metadata},
    )
    root = GroupNode(name="/", sdhdf_class="sdhdf_file", groups={"beam_0": beam})
    return SdhdfDocument(version="4.0", root=root)
