from pathlib import Path

import pytest

from ifc_core.models.ids import IdsSpecification
from ifc_core.services.ids_reader import parse_ids_file

IDS_DATA_DIR = Path("tests/data")
IDS_FIXTURES = sorted(path for path in IDS_DATA_DIR.glob("*.ids"))


@pytest.mark.parametrize("ids_path", IDS_FIXTURES, ids=lambda path: path.name)
def test_parse_ids_file_with_real_ids(ids_path):
    specs = parse_ids_file(ids_path)

    assert len(specs) > 0

    first_spec = specs[0]
    assert first_spec.name
    assert first_spec.applicability
    assert first_spec.requirements

    first_applicability = first_spec.applicability[0]
    assert first_applicability.type
    if first_applicability.type != "entity":
        assert (
            first_applicability.name
            or first_applicability.value
            or first_applicability.property_set
        )

    first_requirement = first_spec.requirements[0]
    assert first_requirement.type
    if first_requirement.type != "entity":
        assert (
            first_requirement.name
            or first_requirement.value
            or first_requirement.property_set
        )


def test_ids_specification_preserves_metadata_fields():
    unbounded_spec = IdsSpecification(
        name="Walls",
        identifier="SPEC-1",
        description="Wall requirements",
        instructions="Provide fire rating on all walls.",
        min_occurs=0,
        max_occurs="unbounded",
        applicability=[],
        requirements=[],
    )

    assert unbounded_spec.description == "Wall requirements"
    assert unbounded_spec.instructions == "Provide fire rating on all walls."
    assert unbounded_spec.min_occurs == 0
    assert unbounded_spec.max_occurs == "unbounded"
    dumped = unbounded_spec.model_dump()
    assert dumped["description"] == "Wall requirements"
    assert dumped["instructions"] == "Provide fire rating on all walls."
    assert dumped["min_occurs"] == 0
    assert dumped["max_occurs"] == "unbounded"

    bounded_spec = IdsSpecification(
        name="Single Building",
        min_occurs=1,
        max_occurs=1,
        applicability=[],
        requirements=[],
    )
    assert bounded_spec.min_occurs == 1
    assert bounded_spec.max_occurs == 1


def test_ids_specification_metadata_defaults_to_none():
    spec = IdsSpecification(name="Minimal", applicability=[], requirements=[])

    assert spec.identifier is None
    assert spec.description is None
    assert spec.instructions is None
    assert spec.min_occurs is None
    assert spec.max_occurs is None


def test_parse_ids_file_retains_description_and_zero_min_occurs():
    specs = parse_ids_file(IDS_DATA_DIR / "IDS_Aedes_example.ids")

    assert len(specs) == 1
    spec = specs[0]
    assert spec.name == "Beglazing"
    assert spec.description == "Glazing in a window"
    assert spec.min_occurs == 0
    assert spec.max_occurs == "unbounded"


def test_parse_ids_file_retains_instructions_and_positive_min_occurs():
    specs = parse_ids_file(IDS_DATA_DIR / "IDS_StructuralSafety.ids")

    assert len(specs) == 1
    spec = specs[0]
    assert spec.name == "Structural safety"
    assert spec.instructions == "Beams must be assessed for security concerns"
    assert spec.min_occurs == 1
    assert spec.max_occurs == "unbounded"


def test_parse_ids_file_retains_metadata_across_multiple_specs():
    specs = parse_ids_file(IDS_DATA_DIR / "IDS_SimpleBIM_examples.ids")

    assert len(specs) == 2

    room_spec, wall_spec = specs
    assert room_spec.name == "Room requirement 1"
    assert room_spec.description == (
        "the model must have rooms, every room must have a name from a list of "
        "allowed values, every room must have a (unique) room number"
    )
    assert room_spec.min_occurs == 1
    assert room_spec.max_occurs == "unbounded"

    assert wall_spec.name == "External wall requirement"
    assert (
        wall_spec.description
        == "if the model has exterior walls, each exterior wall must have a u-value"
    )
    assert wall_spec.min_occurs == 0
    assert wall_spec.max_occurs == "unbounded"


def test_parse_ids_file_retains_bounded_integer_max_occurs(tmp_path):
    ids_xml = """<?xml version="1.0" encoding="UTF-8"?>
<ids:ids xmlns:ids="http://standards.buildingsmart.org/IDS" xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <ids:info>
    <ids:title>Bounded Occurrences</ids:title>
  </ids:info>
  <ids:specifications>
    <ids:specification
      name="Bounded Walls"
      ifcVersion="IFC4"
      description="At most three walls"
      instructions="Verify wall count">
      <ids:applicability minOccurs="1" maxOccurs="3">
        <ids:entity>
          <ids:name>
            <ids:simpleValue>IFCWALL</ids:simpleValue>
          </ids:name>
        </ids:entity>
      </ids:applicability>
      <ids:requirements>
        <ids:attribute>
          <ids:name>
            <ids:simpleValue>Name</ids:simpleValue>
          </ids:name>
        </ids:attribute>
      </ids:requirements>
    </ids:specification>
  </ids:specifications>
</ids:ids>
"""
    ids_path = tmp_path / "bounded.ids"
    ids_path.write_text(ids_xml, encoding="utf-8")

    specs = parse_ids_file(ids_path)

    assert len(specs) == 1
    spec = specs[0]
    assert spec.description == "At most three walls"
    assert spec.instructions == "Verify wall count"
    assert spec.min_occurs == 1
    assert spec.max_occurs == 3
