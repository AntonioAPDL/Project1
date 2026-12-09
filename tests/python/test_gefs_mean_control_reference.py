"""Offline metadata and size observations do not adopt a reduced representation."""
import json
from pathlib import Path
import socket
import sys
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import audit_gefs_mean_control_reference as m


def fixture(tmp_path):
    objects = {}
    root = ET.Element('ListBucketResult')
    for key in m.required_keys('2021-01-22'):
        metadata = {'size': 5231 if key.endswith('.idx') else 13000000,
            'etag': '"fixture-object"', 'last_modified': '2021-01-22T04:00:00.000Z'}
        objects[key] = metadata
        cell = ET.SubElement(root, 'Contents')
        for name, value in [('Key', key), ('Size', metadata['size']), ('ETag', metadata['etag']),
                            ('LastModified', metadata['last_modified'])]:
            ET.SubElement(cell, name).text = str(value)
    raw = tmp_path/'page.xml'; raw.write_bytes(ET.tostring(root))
    inventory = {'study_origin': '2021-01-23', 'weather_issue_date': '2021-01-22',
        'pages': [{'identity': m.storage.handoff.identity(raw)}],
        'objects': {key: value for key, value in objects.items() if '/gec00.' in key}}
    path = tmp_path/'inventory.json'; path.write_text(json.dumps(inventory))
    return path, raw, inventory


def update_page(path, raw, inventory, root):
    raw.write_bytes(ET.tostring(root))
    inventory['pages'][0]['identity'] = m.storage.handoff.identity(raw)
    path.write_text(json.dumps(inventory))


def test_complete_metadata_does_not_qualify_native_or_first_publication(tmp_path, monkeypatch):
    path, _, _ = fixture(tmp_path)
    def forbidden(*args, **kwargs):
        pytest.fail('Offline catalogue must not access the network')
    monkeypatch.setattr(socket, 'socket', forbidden)
    value = m.catalogue_origin(path)
    assert value['required_entries'] == value['present_entries'] == 448
    assert value['missing_keys'] == value['after_cutoff_keys'] == []
    assert value['native_fields_qualified'] is value['first_publication_proven'] is value['source_adopted'] is False


def test_missing_mean_entry_remains_explicit(tmp_path):
    path, raw, inventory = fixture(tmp_path)
    root = ET.fromstring(raw.read_bytes()); removed = root[0].findtext('Key'); root.remove(root[0])
    update_page(path, raw, inventory, root)
    value = m.catalogue_origin(path)
    assert value['missing_keys'] == [removed]
    assert value['present_entries'] == 447


def test_late_mean_metadata_not_hidden_by_complete_listing(tmp_path):
    path, raw, inventory = fixture(tmp_path)
    root = ET.fromstring(raw.read_bytes())
    root[0].find('LastModified').text = '2021-01-24T00:00:00Z'
    update_page(path, raw, inventory, root)
    value = m.catalogue_origin(path)
    assert value['after_cutoff_keys'] == [root[0].findtext('Key')]


def test_duplicate_required_key_rejected(tmp_path):
    path, raw, inventory = fixture(tmp_path)
    root = ET.fromstring(raw.read_bytes()); root.append(ET.fromstring(ET.tostring(root[0])))
    update_page(path, raw, inventory, root)
    with pytest.raises(ValueError, match='duplicate_required'):
        m.catalogue_origin(path)


def test_raw_listing_hash_change_rejected(tmp_path):
    path, raw, _ = fixture(tmp_path)
    raw.write_bytes(raw.read_bytes()+b'\n')
    with pytest.raises(ValueError, match='identity_changed'):
        m.catalogue_origin(path)


def test_existing_control_metadata_must_match_raw_xml(tmp_path):
    path, _, inventory = fixture(tmp_path)
    next(iter(inventory['objects'].values()))['etag'] = '"changed"'
    path.write_text(json.dumps(inventory))
    with pytest.raises(ValueError, match='control_and_existing_inventory_differ'):
        m.catalogue_origin(path)


def test_wrong_issue_rejected_before_catalogue(tmp_path):
    path, _, inventory = fixture(tmp_path)
    inventory['weather_issue_date'] = '2021-01-23'
    path.write_text(json.dumps(inventory))
    with pytest.raises(ValueError, match='issue_mismatch'):
        m.catalogue_origin(path)


def test_conditional_count_and_native_cap_bounds_are_not_retention_claims():
    result = m.representation_counts({'control_selected_body_bytes': 21_202_564,
        'native_selected_body_bytes': 643_799_383})
    assert result['original_native_fields'] == 6944
    assert result['conditional_candidate_native_fields'] == 448
    assert result['field_and_object_count_reduction_fraction'] == pytest.approx(29/31)
    assert result['conditional_provider_mean_body_upper_bound_at_existing_field_cap'] == 469_762_048
    assert result['conditional_candidate_native_body_upper_bound_with_measured_control'] == 490_964_612
    assert result['conditional_native_body_saving_lower_bound'] == 152_834_771
    assert result['provider_mean_selected_body_bytes'] is result['all51_byte_saving_estimate'] is None
    assert result['retention_policy_adopted'] is False
    assert result['mean_participation_precision_and_numerical_equivalence_not_established'] is True
