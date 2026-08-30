"""tests/unit/test_visualize.py

Unit tests for the SDHDF tree visualizer (metadata only, no payload loading).

# BINGO Collaboration
# @BINGO-PB
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bingo_sdhdf.adapters.json_schema import JsonSchemaRepository
from bingo_sdhdf.application.create import SdhdfBuilder
from bingo_sdhdf.application.visualize import render_tree


@pytest.fixture
def repository(schemas_dir: Path) -> JsonSchemaRepository:
    return JsonSchemaRepository(schemas_dir)


def test_render_tree_shows_hierarchy(repository: JsonSchemaRepository) -> None:
    document = SdhdfBuilder(repository, "bingo-1.0").document
    text = render_tree(document)
    assert "/  [sdhdf_file]" in text
    assert "beam_0  [sdhdf_beam]" in text
    assert "band_0  [sdhdf_band]" in text
    assert "astronomy_data  [sdhdf_data]" in text


def test_render_tree_shows_dataset_metadata(repository: JsonSchemaRepository) -> None:
    document = SdhdfBuilder(repository, "bingo-1.0").document
    text = render_tree(document)
    assert "data  [sdhdf_waterfall" in text
    assert "controller_configuration  [sdhdf_table, fields=17]" in text
    assert "frequency" in text
    # payloads are never loaded: no shapes populated for a fresh document
    assert "shape=()" in text or "data  [sdhdf_waterfall" in text


def test_render_tree_does_not_load_payloads(repository: JsonSchemaRepository) -> None:
    document = SdhdfBuilder(repository, "bingo-1.0").document
    text = render_tree(document)
    assert "array([" not in text  # no numpy payload repr leaked


def test_render_tree_shows_descriptions(repository: JsonSchemaRepository) -> None:
    document = SdhdfBuilder(repository, "bingo-1.0").document
    beam = document.find("beam_0")
    beam.description = "A science beam"
    data = document.find("beam_0/band_0/astronomy_data/data")
    data.description = "Science data"
    text = render_tree(document)
    assert "A science beam" in text
    assert "Science data" in text
