import ifcopenshell

from ifc_core import IfcStore
from ifc_core.services.discovery.spatial import get_entity_counts


def test_get_spatial_tree(real_ifc_store):
    sites = real_ifc_store.get_spatial_tree(parent_guid=None)
    assert len(sites) > 0

    # Traverse down to test Virtual Node generation
    # Site -> Building -> Storey
    first_site = sites[0]
    buildings = real_ifc_store.get_spatial_tree(parent_guid=first_site.guid)

    storeys = []
    for b in buildings:
        storeys.extend(real_ifc_store.get_spatial_tree(parent_guid=b.guid))

    for s in storeys:
        if s.type == "IfcBuildingStorey":
            virtual_nodes = real_ifc_store.get_spatial_tree(parent_guid=s.guid)
            for v in virtual_nodes:
                # Based on the user requirement, virutal nodes look like <parent_guid>:<ifc_class>
                assert ":" in v.guid
                assert v.has_children is False
                assert v.element_count > 0


def test_get_psets(real_ifc_store):
    psets = real_ifc_store.get_psets()
    assert len(psets) > 0


def test_get_materials(real_ifc_store):
    mats = real_ifc_store.get_materials()
    assert len(mats) > 0


def test_get_entity_counts_grouped(real_ifc_store):
    counts = real_ifc_store.get_entity_counts()
    assert isinstance(counts, dict)
    assert "all" in counts
    assert "building" in counts
    assert "finishing_furniture" in counts
    assert "distribution" in counts
    
    # Each list should contain CountedItem elements
    for cat in ("all", "building", "finishing_furniture", "distribution"):
        assert isinstance(counts[cat], list)
        for item in counts[cat]:
            assert hasattr(item, "name")
            assert hasattr(item, "element_count")


def test_get_entity_counts_does_not_mutate_model(mock_ifc_store):
    model = mock_ifc_store._model
    max_id_before = model.getMaxId()
    entity_count_before = len(list(model))

    counts = mock_ifc_store.get_entity_counts()

    assert len(counts["all"]) > 0
    assert model.getMaxId() == max_id_before
    assert len(list(model)) == entity_count_before


def test_get_entity_counts_forbids_create_and_remove(monkeypatch):
    model = ifcopenshell.file(schema="IFC4")
    model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcDoor", GlobalId=ifcopenshell.guid.new())

    max_id_before = model.getMaxId()
    entity_count_before = len(list(model))
    mutation_calls = []

    def _forbid_create(*args, **kwargs):
        mutation_calls.append("create_entity")
        raise RuntimeError("create_entity must not be called")

    def _forbid_remove(*args, **kwargs):
        mutation_calls.append("remove")
        raise RuntimeError("remove must not be called")

    monkeypatch.setattr(model, "create_entity", _forbid_create)
    monkeypatch.setattr(model, "remove", _forbid_remove)

    counts = get_entity_counts(model)

    assert mutation_calls == []
    assert {item.name: item.element_count for item in counts["all"]} == {
        "IfcDoor": 1,
        "IfcWall": 1,
    }
    assert model.getMaxId() == max_id_before
    assert len(list(model)) == entity_count_before


def test_get_entity_counts_category_precedence():
    model = ifcopenshell.file(schema="IFC4")
    # Building elements
    model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcWall", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcSlab", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcBeam", GlobalId=ifcopenshell.guid.new())
    # Finishing & furniture (door/window/stair/railing inherit from IfcBuildingElement)
    model.create_entity("IfcDoor", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcDoor", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcWindow", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcWindow", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcWindow", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcStair", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcRailing", GlobalId=ifcopenshell.guid.new())
    model.create_entity("IfcFurniture", GlobalId=ifcopenshell.guid.new())
    # Distribution elements
    model.create_entity("IfcFlowTerminal", GlobalId=ifcopenshell.guid.new())
    # Spatial product (belongs only in "all")
    model.create_entity("IfcBuildingStorey", GlobalId=ifcopenshell.guid.new())

    store = IfcStore(model=model)
    counts = store.get_entity_counts()

    by_cat = {
        cat: {item.name: item.element_count for item in items}
        for cat, items in counts.items()
    }

    assert by_cat["building"] == {
        "IfcBeam": 1,
        "IfcSlab": 1,
        "IfcWall": 2,
    }
    assert by_cat["finishing_furniture"] == {
        "IfcDoor": 2,
        "IfcFurniture": 1,
        "IfcRailing": 1,
        "IfcStair": 1,
        "IfcWindow": 3,
    }
    assert by_cat["distribution"] == {
        "IfcFlowTerminal": 1,
    }
    assert by_cat["all"] == {
        "IfcBeam": 1,
        "IfcBuildingStorey": 1,
        "IfcDoor": 2,
        "IfcFlowTerminal": 1,
        "IfcFurniture": 1,
        "IfcRailing": 1,
        "IfcSlab": 1,
        "IfcStair": 1,
        "IfcWall": 2,
        "IfcWindow": 3,
    }
    # Verify deterministic alphabetical ordering
    assert [item.name for item in counts["all"]] == sorted(by_cat["all"].keys())


def test_get_entity_counts_empty_model():
    model = ifcopenshell.file(schema="IFC4")
    max_id_before = model.getMaxId()

    counts = get_entity_counts(model)

    assert counts == {
        "all": [],
        "building": [],
        "finishing_furniture": [],
        "distribution": [],
    }
    assert model.getMaxId() == max_id_before


