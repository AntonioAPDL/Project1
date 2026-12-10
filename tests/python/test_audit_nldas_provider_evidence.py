"""Guard scientific scope and irreversible evidence promotion; no source downloads."""
import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[2] / 'scripts/audit_nldas_provider_evidence.py'
SPEC = importlib.util.spec_from_file_location('nldas_provider', PATH)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)


def assess(start='1993-01-01', end='2020-09-25', cutoff='2021-01-23T23:59:00Z', **kwargs):
    return m.assess_candidate('NLDAS_NOAH0125_H', 'SoilM_0_10cm', start, end, cutoff, **kwargs)


def test_conversion_assertion_never_closes_historical_or_policy_criteria():
    result = assess()
    assert result['format_conversion'].startswith('DOCUMENTARILY_SUPPORTED')
    assert result['historical_numerical_edition'] == 'UNKNOWN'
    assert result['historical_publication_by_cutoff'] == 'UNKNOWN'
    assert result['original_edition_recovered_by_this_packet'] is False
    assert result['disposition'] == 'HOLD_FOR_ORIGINAL_EDITION_REQUIREMENT'
    assert not result['known_rerun_date_overlap']


@pytest.mark.parametrize('start,end,overlap', [
    ('2022-07-31', '2022-07-31', False), ('2022-07-31', '2022-08-01', True),
    ('2022-08-01', '2022-08-01', True), ('2024-03-01', '2024-03-01', True),
    ('2024-03-02', '2024-03-02', False), ('1993-01-01', '2024-04-01', True),
])
def test_rerun_overlap_includes_both_documented_boundary_dates(start, end, overlap):
    assert assess(start, end, '2025-01-01T00:00:00Z')['known_rerun_date_overlap'] is overlap


@pytest.mark.parametrize('cutoff,expected', [
    ('2022-12-25T23:59:00Z', 'DOCUMENTED_POST_CUTOFF_RERUN_CANNOT_STAND_FOR_ORIGINAL_EDITION'),
    ('2024-06-07T23:59:00Z', 'DOCUMENTED_RERUN_RELEASE_DAY_CYCLE_UNKNOWN'),
    ('2024-06-08T00:00:00Z', 'DOCUMENTED_RERUN_PRECEDES_CUTOFF_OTHER_ELIGIBILITY_STILL_UNKNOWN'),
])
def test_release_date_is_not_an_invented_release_hour(cutoff, expected):
    result = assess('2022-08-01', '2022-08-01', cutoff)
    assert result['known_rerun_interpretation'] == expected
    assert result['historical_publication_by_cutoff'] == 'UNKNOWN'


def test_information_cutoff_uses_utc_day():
    result = assess('2022-08-01', '2022-08-01', '2024-06-06T18:00:00-07:00')
    assert result['known_rerun_interpretation'] == 'DOCUMENTED_RERUN_RELEASE_DAY_CYCLE_UNKNOWN'


@pytest.mark.parametrize('product,field', [
    ('NLDAS_NOAH0125_H', 'Rainf'), ('NLDAS_NOAH0125_H', 'SMLiq_0_10cm'),
    ('NLDAS_NOAH0125_M', 'SoilM_0_10cm'), ('NLDAS_FORA0125_MC', 'Rainf'),
    ('NLDAS_FORB0125_H', 'Rainf'), ('NLDAS_MOS0125_H', 'SoilM_0_10cm'),
])
def test_same_variable_label_other_physical_quantity_or_collection_refused(product, field):
    with pytest.raises(ValueError, match='product/field'):
        m.assess_candidate(product, field, '1993-01-01', '2020-09-25', '2021-01-23T23:59:00Z')


@pytest.mark.parametrize('start,end,cutoff', [
    ('2020-01-02', '2020-01-01', '2021-01-23T23:59:00Z'),
    ('2020-01-01', '2022-01-01', '2021-01-23T23:59:00Z'),
    ('2020-01-01', '2020-01-02', '2021-01-23T23:59:00'),
    ('20200101', '2020-01-02', '2021-01-23T23:59:00Z'),
])
def test_temporal_claim_outside_scope_is_refused(start, end, cutoff):
    with pytest.raises(ValueError):
        assess(start, end, cutoff)


def test_existing_owner_policy_cannot_be_silently_replaced():
    with pytest.raises(ValueError, match='policy cannot be changed'):
        assess(policy='accept_provider_conversion')


def test_private_response_digest_binds_transcription_without_disclosure(tmp_path, monkeypatch):
    source = tmp_path / 'private.txt'
    source.write_bytes(b'private scientific reply\n')
    monkeypatch.setattr(m, 'REVIEWED_RESPONSE_SHA256', m.hashlib.sha256(source.read_bytes()).hexdigest())
    result = m.audit(source)
    assert result['private_response_binding']['bytes'] == source.stat().st_size
    text = m.json.dumps(result)
    assert str(source) not in text and 'private scientific reply' not in text
    assert not any(result[k] for k in ('source_adopted', 'policy_modified', 'article_changed',
                                      'reference_results_modified', 'controller_mutated'))
    source.write_bytes(b'changed private reply')
    with pytest.raises(ValueError, match='human-reviewed'):
        m.audit(source)


def test_reply_and_report_limits_exclusive_creation(tmp_path, monkeypatch):
    source = tmp_path / 'private.txt'
    source.write_bytes(b'123')
    monkeypatch.setattr(m, 'MAXIMUM_RESPONSE_BYTES', 2)
    with pytest.raises(ValueError, match='bounded size'):
        m.bind_reviewed_response(source)
    target = tmp_path / 'result.json'
    m.write_report({'scientific_status': 'HOLD'}, target)
    with pytest.raises(FileExistsError):
        m.write_report({'scientific_status': 'PASS'}, target)
    monkeypatch.setattr(m, 'MAXIMUM_OUTPUT_BYTES', 1)
    absent = tmp_path / 'too_large.json'
    with pytest.raises(ValueError, match='output limit'):
        m.write_report({'large': True}, absent)
    assert not absent.exists()
