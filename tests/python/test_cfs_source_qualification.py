"""Offline source provenance, actual-link discovery and finite-scope semantics."""
import hashlib
import importlib.util
import json
from pathlib import Path
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("cfs_sources", ROOT/"scripts/cfs_source_qualification.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def capture(body, *, url=None, **changes):
    if isinstance(body, str):
        body = body.encode()
    row = {"id": "fixture", "url": url or mod.NCEI_ROOTS["early"],
           "status": 200, "complete": True, "body": body,
           "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    row.update(changes)
    return row


XML = '''<?xml version="1.0"?>
<catalog xmlns="http://www.unidata.ucar.edu/namespaces/thredds/InvCatalog/v1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink">
 <service name="all" serviceType="Compound" base="">
  <service name="download" serviceType="HTTPServer" base="/thredds/fileServer/"/>
  <service name="dap" serviceType="OPENDAP" base="/thredds/dodsC/"/>
 </service>
 <catalogRef xlink:href="1993/catalog.xml" xlink:title="1993 sources"/>
 <documentation xlink:href="/oa/prod-cfs-reanalysis/release.html" type="release"/>
 <dataset name="early family">
  <metadata inherited="true"><serviceName>all</serviceName><dataFormat>GRIB2</dataFormat></metadata>
  <dataset name="prate.gdas.19930101.grb2" ID="parent" urlPath="model-cfs_reanl_ts/1993/prate.grb2">
   <date type="modified">2026-01-01T00:00:00Z</date>
   <timeCoverage><start>1993-01-01T00:00:00Z</start><end>1993-01-02T00:00:00Z</end></timeCoverage>
   <variables><variable name="prate" units="kg m-2 s-1">Surface precipitation rate</variable></variables>
  </dataset>
 </dataset>
</catalog>'''


def test_initial_manifest_is_only_two_known_catalogues_and_never_fits():
    manifest = mod.initial_metadata_manifest()
    assert {t["url"] for t in manifest["tasks"]} == set(mod.NCEI_ROOTS.values())
    assert len(manifest["tasks"]) == 2
    assert all(t["category"] == "metadata" and t["automatic_retries"] == 0 for t in manifest["tasks"])
    assert not manifest["source_recipe_adopted"] and manifest["model_fits_started"] == 0


def test_thredds_compound_services_and_inherited_names_resolve_actual_paths():
    result = mod.parse_catalog_capture(capture(XML))
    assert result["representation"] == "THREDDS_XML"
    row = next(x for x in result["datasets"] if x["id"] == "parent")
    assert row["metadata"]["dataFormat"] == "GRIB2"
    assert {a["service_type"] for a in row["access"]} == {"HTTPServer", "OPENDAP"}
    assert {a["url"] for a in row["access"]} == {
        "https://www.ncei.noaa.gov/thredds/fileServer/model-cfs_reanl_ts/1993/prate.grb2",
        "https://www.ncei.noaa.gov/thredds/dodsC/model-cfs_reanl_ts/1993/prate.grb2"}
    assert row["variables"][0]["units"] == "kg m-2 s-1"
    assert row["dates"][0]["role"] == "catalogue_date_not_proven_publication"
    assert row["availability"] == result["availability"] == "UNKNOWN"
    assert row["numerical_edition"] == "UNKNOWN"


def test_xml_access_without_declared_service_cannot_invent_route():
    xml = XML.replace('<serviceName>all</serviceName>', '<serviceName>nonexistent</serviceName>')
    result = mod.parse_catalog_capture(capture(xml))
    assert all(not x["access"] for x in result["datasets"])


def test_explicit_access_service_can_differ_from_dataset_inherited_service():
    xml = XML.replace('<date type="modified">', '<access serviceName="download" urlPath="different.grb2"/><date type="modified">')
    row = mod.parse_catalog_capture(capture(xml))["datasets"][1]
    assert any(x["url"].endswith('/different.grb2') for x in row["access"])


@pytest.mark.parametrize("body", [
    XML.replace('<service name="dap"', '<service name="download"'),
    XML.replace('</catalog>', ''),
    '<!DOCTYPE catalog [<!ENTITY a "secret">]><catalog/>',
    '<?xml version="1.0"?><unexpected/>'
])
def test_ambiguous_malformed_and_entity_xml_fail(body):
    with pytest.raises(ValueError):
        mod.parse_catalog_capture(capture(body))


def test_html_uses_advertised_literal_action_without_evaluating_script():
    body = '''<script>https://example.invalid/not-evidence.idx</script>
    <a href="javascript:void(0)" onclick="get_ajax_with_history('/datasets/d093000/dataaccess/', 'Data Access')">Access</a>
    <a href="/datasets/d093000/release.html">Release</a>
    <a href="https://user:password@gdex.ucar.edu/private">Do not retain credentials</a>
    <a href="native.grb2">Native field</a><a href="native.inv">Actual index</a>'''
    result = mod.parse_catalog_capture(capture(body, url='https://gdex.ucar.edu/datasets/d093000/'))
    assert any(x['url'].endswith('/dataaccess/') for x in result['links'])
    assert any(x['kind'] == 'advertised_message_index' for x in result['links'])
    assert not any('password' in x['url'] or 'not-evidence' in x['url'] for x in result['links'])
    assert not any(x['url'].endswith('.idx') for x in result['links'])


@pytest.mark.parametrize('changes', [{'status': 429}, {'complete': False}, {'truncated': True}])
def test_access_failure_is_unknown_not_missing_historical_data(changes):
    result = mod.parse_catalog_capture(capture('unavailable', **changes))
    assert result['metadata_status'] == result['complete_history'] == 'UNKNOWN'
    assert not result['links'] and 'historical coverage is unresolved' in result['reason']


@pytest.mark.parametrize('changes', [
    {'sha256': '0'*64}, {'bytes': 0},
    {'task': {'max_body_bytes': 2}}, {'task': {'max_body_bytes': True}},
    {'url': 'https://user:secret@www.ncei.noaa.gov/private'}
])
def test_capture_integrity_scope_and_credentials_fail(changes):
    with pytest.raises(ValueError):
        mod.parse_catalog_capture(capture('<html>metadata</html>', **changes))


def test_followup_is_only_linked_metadata_in_right_family():
    body = '''<a href="1993/catalog.xml">1993</a>
      <a href="https://www.ncei.noaa.gov/thredds/catalog/model-cfs_v2_anl_ts/catalog.xml">Wrong family</a>
      <a href="native.grb2">Not a metadata request</a>
      <a href="https://evil.invalid/catalog.xml">External</a>'''
    parsed = mod.parse_catalog_capture(capture(body))
    result = mod.propose_descendants(parsed, family='early', depth=0)
    assert len(result['tasks']) == 1 and len(result['not_requested']) == 3
    assert result['tasks'][0]['url'].endswith('/model-cfs_reanl_ts/1993/catalog.xml')
    assert result['tasks'][0]['parent_sha256'] == parsed['source_identity']['sha256']
    again = mod.propose_descendants(parsed, family='early', depth=0, scheduled=result['tasks'])
    assert again['tasks'] == []


def test_depth_descendant_and_total_limits_cannot_silently_truncate_or_reset():
    parsed = mod.parse_catalog_capture(capture('<a href="1993/catalog.xml">child</a>'))
    assert not mod.propose_descendants(parsed, family='early', depth=3)['tasks']
    previous = [{'url': 'prior'+str(i), 'family': 'early', 'depth': 1} for i in range(10)]
    with pytest.raises(ValueError):
        mod.propose_descendants(parsed, family='early', depth=0, scheduled=previous)
    with pytest.raises(ValueError):
        mod.propose_descendants(parsed, family='early', depth=0, max_requests=0)
    with pytest.raises(ValueError):
        mod.propose_descendants(parsed, family='modern', depth=0)


def fact(kind, **extra):
    return {'fact': kind, 'source_url': 'https://gdex.ucar.edu/datasets/d093000/release.html',
            'source_sha256': 'a'*64, 'reviewed': True, 'applies_to_parent_or_cohort': True, **extra}


def test_identified_cohort_before_origin_can_include_1993_without_1993_release():
    record = {'parent_identified': True, 'reviewed_evidence': [
        fact('identified_original_or_eligible_corrected_edition'),
        fact('publication_bounds', lower_utc='2010-03-01T00:00:00Z', upper_utc='2010-04-01T00:00:00Z')]}
    result = mod.assess_historical_evidence(record)
    assert result['eligible_edition_and_availability']
    assert result['complete_history'] == result['scientific_adoption'] == 'UNKNOWN'
    assert not result['source_recipe_adopted']


def test_current_hash_format_archive_date_and_diagnostics_cannot_prove_original():
    record = {'parent_identified': True, 'native_processing_passed': True,
              'reviewed_evidence': [fact('archive_modified_before_cutoff'), fact('format_GRIB2')]}
    result = mod.assess_historical_evidence(record)
    assert result['numerical_edition'] == result['availability'] == 'UNKNOWN'
    assert result['current_numerical_diagnostic_allowed'] and not result['eligible_edition_and_availability']


def test_faithful_conversion_needs_identified_eligible_parent_and_verification():
    record = {'parent_identified': True, 'reviewed_evidence': [fact('faithful_transformation_verified')]}
    assert mod.assess_historical_evidence(record)['numerical_edition'] == 'UNKNOWN'
    record['reviewed_evidence'].append(fact('eligible_parent_edition'))
    assert mod.assess_historical_evidence(record)['numerical_edition'] == 'PASS'


@pytest.mark.parametrize('lower,upper,expected', [
    ('2020-12-01T00:00:00Z', '2021-01-05T00:00:00Z', 'PASS'),
    ('2021-01-31T00:00:00Z', '2021-02-01T00:00:00Z', 'FAIL'),
    ('2021-01-23T00:00:00Z', '2021-01-24T12:00:00Z', 'UNKNOWN')])
def test_publication_bounds_remain_precision_aware(lower, upper, expected):
    result = mod.assess_historical_evidence({'reviewed_evidence': [fact('publication_bounds', lower_utc=lower, upper_utc=upper)]})
    assert result['availability'] == expected


def test_proven_later_edition_fails_and_unreviewed_claims_do_not_pass():
    record = {'parent_identified': True, 'reviewed_evidence': [
        fact('identified_original_or_eligible_corrected_edition', reviewed=False)]}
    assert mod.assess_historical_evidence(record)['numerical_edition'] == 'UNKNOWN'
    record['reviewed_evidence'].append(fact('known_later_reprocessed_edition'))
    assert mod.assess_historical_evidence(record)['numerical_edition'] == 'FAIL'


@pytest.mark.parametrize('record', [
    {'reviewed_evidence': [fact('publication_bounds', lower_utc='2021-01-02', upper_utc='2021-01-03')]},
    {'reviewed_evidence': [fact('publication_bounds', lower_utc='2021-02-01T00:00:00Z', upper_utc='2020-01-01T00:00:00Z')]},
    {'reviewed_evidence': [fact('original', source_sha256='not-a-hash')]}
])
def test_missing_bindings_naive_dates_and_reversed_intervals_fail(record):
    with pytest.raises(ValueError):
        mod.assess_historical_evidence(record)


def test_file_candidates_retain_actual_service_and_date_hints_not_qualification():
    parsed = mod.parse_catalog_capture(capture(XML))
    rows = mod.sourcefile_candidates(parsed, '1993-01-01')
    assert len(rows) == 1 and rows[0]['date_hint_match']
    assert rows[0]['variable_name_hints']['precipitation']
    assert rows[0]['physical_definition'] == rows[0]['availability'] == 'UNKNOWN'
    assert not rows[0]['native_values_qualified']
    assert len(rows[0]['access']) == 2
    assert not any(x['url'].endswith('.idx') for x in rows[0]['access'])


def test_all_source_functions_are_offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Source qualification attempted networking')
    monkeypatch.setattr(socket, 'socket', forbidden)
    parsed = mod.parse_catalog_capture(capture(XML))
    mod.initial_metadata_manifest()
    mod.propose_descendants(parsed, family='early', depth=0)
    mod.sourcefile_candidates(parsed, '1993-01-01')
    mod.assess_historical_evidence({})
    assert {x['collection'] for x in mod.named_ncar_routes()} == set(mod.COLLECTIONS)


def prior_fixture(tmp_path):
    """Synthetic 17-source published bundle, isolated from live receipts."""
    sources = []
    urls = ['https://gdex.ucar.edu/datasets/'+c+'/' for c in ('d093000', 'd094000', 'd094001')]
    urls += ['https://gdex.ucar.edu/datasets/d093000/metadata/fixture'+str(i)+'.html' for i in range(14)]
    for i, url in enumerate(urls):
        collection = url.split('/')[4]
        body = ('<a href="javascript:void(0)" onclick="get_ajax_with_history(\''+
                '/datasets/'+collection+'/dataaccess/\', \'Data Access\')">Access</a>').encode()
        path = tmp_path/('source'+str(i)+'.html')
        path.write_bytes(body)
        row = capture(body, url=url)
        row.pop('body')
        row.update(body_path=str(path), id='cfs_'+str(i))
        sources.append(row)
    receipt = tmp_path/'institutional_metadata_receipt.json'
    receipt.write_text(json.dumps({'records': sources[:8]}))
    review = tmp_path/'cfs_fragment_review.json'
    review.write_text(json.dumps({'schema': 'stage1_offline_cfs_linked_fragments_review_v1', 'sources': sources[8:]}))
    execution = tmp_path/'published_execution.json'
    execution.write_text(json.dumps({'kind': 'stage1_weather_source_qualification_execution',
                                    'evidence': [mod.identity(receipt), mod.identity(review)]}))
    return execution, sources


def test_retained_loader_binds_published_receipts_and_all17_source_bodies(tmp_path):
    execution, sources = prior_fixture(tmp_path)
    retained = mod.load_retained_evidence(execution)
    assert len(retained['sources']) == 17
    assert retained['gates']['availability'] == 'UNKNOWN'
    assert not retained['source_recipe_adopted']
    plan = mod.ncar_fallback_manifest(retained)
    assert len(plan['reused']) == 3 and len(plan['tasks']) == 4
    tasks = {x['id']: x for x in plan['tasks']}
    assert tasks['cfs_d093001_collection']['url'].endswith('/d093001/')
    assert not any(x['url'].endswith('/d093001/dataaccess/') for x in plan['tasks'])
    assert all('parent_sha256' in t for t in plan['tasks'] if t['depth'] == 1)


def test_changed_retained_source_body_cannot_reuse_earlier_identity(tmp_path):
    execution, sources = prior_fixture(tmp_path)
    Path(sources[-1]['body_path']).write_text('changed numerical metadata')
    with pytest.raises(ValueError, match='identity differs'):
        mod.load_retained_evidence(execution)


def test_changed_published_receipt_and_wrong_evidence_kind_fail(tmp_path):
    execution, sources = prior_fixture(tmp_path)
    receipt = tmp_path/'institutional_metadata_receipt.json'
    receipt.write_text('{}')
    with pytest.raises(ValueError, match='Prior execution evidence'):
        mod.load_retained_evidence(execution)
    execution.write_text('{"kind":"unrelated"}')
    with pytest.raises(ValueError):
        mod.load_retained_evidence(execution)


def test_fallback_requires_bound_prior_evidence_and_literal_action():
    with pytest.raises(ValueError):
        mod.ncar_fallback_manifest({'sources': []})
    retained = {'kind': 'bound_prior_cfs_sources', 'sources': [
        capture('<script>var template="/datasets/" + dataset + "/dataaccess/";</script>',
                url='https://gdex.ucar.edu/datasets/d093000/')]}
    plan = mod.ncar_fallback_manifest(retained)
    assert not any(x['url'].endswith('/d093000/dataaccess/') for x in plan['tasks'])


def test_conflicting_applicable_publication_evidence_cannot_be_averaged():
    evidence = [fact('publication_bounds', lower_utc='2010-01-01T00:00:00Z', upper_utc='2010-02-01T00:00:00Z'),
                fact('publication_bounds', lower_utc='2020-01-01T00:00:00Z', upper_utc='2020-02-01T00:00:00Z')]
    with pytest.raises(ValueError, match='Conflicting'):
        mod.assess_historical_evidence({'reviewed_evidence': evidence})


def test_same_edition_publication_can_qualify_later_origin_but_not_earlier():
    record = {'parent_identified': True, 'reviewed_evidence': [
        fact('identified_original_or_eligible_corrected_edition'),
        fact('publication_bounds', lower_utc='2021-01-31T00:00:00Z', upper_utc='2021-02-01T00:00:00Z')]}
    assert not mod.assess_historical_evidence(record)['eligible_edition_and_availability']
    assert mod.assess_historical_evidence(record, '2021-02-07T23:59:00Z')['eligible_edition_and_availability']


def test_no_file_date_hint_is_not_proof_of_missing_day_or_wrong_coverage():
    parsed = mod.parse_catalog_capture(capture(XML))
    result = mod.sourcefile_candidates(parsed, '2020-09-30')[0]
    assert not result['date_hint_match']
    assert result['physical_definition'] == result['numerical_edition'] == 'UNKNOWN'


def test_liquid_parameter_is_warned_even_if_units_and_values_might_match():
    xml = XML.replace('prate.gdas.19930101.grb2', 'soill.gdas.19930101.grb2')
    parsed = mod.parse_catalog_capture(capture(xml))
    assert mod.sourcefile_candidates(parsed, '1993-01-01')[0]['variable_name_hints']['liquid_only_warning']


def test_actual_literal_filelist_and_lazy_table_actions_preserve_parent_bindings():
    body = '''<a href="javascript:void(0)" onclick="get_ds_content('/datasets/d093001/filelist/2')">files</a>
    <img onload="getAjaxContent('GET', null, '/datasets/d093001/metadata/parameter-detail.html', 'content')">
    <a onclick="popModalWindowWithGetUrl(950, 600, '/cgi-bin/transform?dsnum=d093001&amp;view=prodcov&amp;formatCode=3&amp;pcode=7-0.2-1:2.0.192')">soil mapping</a>'''
    parsed = mod.parse_catalog_capture(capture(body, url='https://gdex.ucar.edu/datasets/d093001/'))
    result = mod.propose_descendants(parsed, family='early', depth=0)
    assert len(result['tasks']) == 3
    assert any('/filelist/2' in x['url'] for x in result['tasks'])
    assert any('dsnum=d093001&view=prodcov' in x['url'] for x in result['tasks'])
    assert all(x['parent_sha256'] == parsed['source_identity']['sha256'] for x in result['tasks'])


def test_metadata_transform_wrong_family_and_arbitrary_view_are_not_scheduled():
    body = '''<a onclick="popModalWindowWithGetUrl(950, 600, '/cgi-bin/transform?dsnum=d094000&amp;view=prodcov')">wrong family</a>
    <a onclick="popModalWindowWithGetUrl(950, 600, '/cgi-bin/transform?dsnum=d093001&amp;view=download')">not metadata</a>'''
    parsed = mod.parse_catalog_capture(capture(body, url='https://gdex.ucar.edu/datasets/d093001/'))
    assert not mod.propose_descendants(parsed, family='early', depth=0)['tasks']


@pytest.mark.parametrize('status,expected_exit', [(200, 0), (404, 2), (429, 2)])
def test_cli_review_distinguishes_complete_metadata_and_blocked_access(tmp_path, capsys, status, expected_exit):
    row = capture('<a href="1993/catalog.xml">child</a>', status=status)
    body = tmp_path/'body.html'
    body.write_bytes(row.pop('body'))
    row['body_path'] = str(body)
    receipt = tmp_path/'receipt.json'
    receipt.write_text(json.dumps({'records': [row]}))
    assert mod.main(['review-receipt', '--receipt', str(receipt)]) == expected_exit
    result = json.loads(capsys.readouterr().out)
    assert result['all_metadata_parsed'] == (status == 200)
    assert result['complete_history'] == 'UNKNOWN' and not result['source_recipe_adopted']


def test_duplicate_receipt_urls_need_explicit_attempt_selection(tmp_path):
    row = capture('metadata')
    body = tmp_path/'body.html'
    body.write_bytes(row.pop('body'))
    row['body_path'] = str(body)
    receipt = tmp_path/'receipt.json'
    receipt.write_text(json.dumps({'records': [row, row]}))
    with pytest.raises(ValueError, match='Duplicate metadata URLs'):
        mod.review_receipt(receipt)


def test_duplicate_json_cannot_override_capture_scope(tmp_path):
    receipt = tmp_path/'receipt.json'
    receipt.write_text('{"records":[],"records":[]}')
    with pytest.raises(ValueError, match='Duplicate JSON'):
        mod.review_receipt(receipt)


def test_recovered_tds_catalogue_can_propose_only_selected_advertised_year():
    url = 'https://tds.gdex.ucar.edu/thredds/catalog/files/d094001/catalog.html'
    body = '<a href="2020/catalog.html">2020</a><a href="2021/catalog.html">2021</a><a href="/thredds/catalog.html">server</a>'
    parsed = mod.parse_catalog_capture(capture(body, url=url))
    chosen = 'https://tds.gdex.ucar.edu/thredds/catalog/files/d094001/2020/catalog.html'
    result = mod.propose_descendants(parsed, family='modern', depth=0, selected_urls=[chosen])
    assert len(result['tasks']) == 1 and result['tasks'][0]['url'] == chosen
    assert result['tasks'][0]['parent_sha256'] == parsed['source_identity']['sha256']
    assert not result['tasks'][0].get('service_recovery_authorized', False)


def test_selected_descendants_cannot_invent_an_index_or_cross_stream():
    url = 'https://tds.gdex.ucar.edu/thredds/catalog/files/d094001/catalog.html'
    parsed = mod.parse_catalog_capture(capture('<a href="2020/catalog.html">2020</a>', url=url))
    with pytest.raises(ValueError, match='actually advertised'):
        mod.propose_descendants(parsed, family='modern', depth=0, selected_urls=[url+'.idx'])
    with pytest.raises(ValueError, match='registered stream'):
        mod.propose_descendants(parsed, family='early', depth=0)


@pytest.mark.parametrize('service,expected', [
    ('fileServer', 'advertised_native_parent'),
    ('dodsC', 'advertised_subset_service'),
    ('ncss/grid', 'advertised_subset_service'),
    ('cdmremote', 'advertised_transformed_service'),
    ('cdmrfeature/grid', 'advertised_transformed_service'),
    ('wms', 'advertised_metadata_or_visualization_service'),
    ('iso', 'advertised_metadata_or_visualization_service'),
    ('uddc', 'advertised_metadata_or_visualization_service'),
    ('notebook', 'advertised_metadata_or_visualization_service')])
def test_service_semantics_precede_grib_filename_suffix(service, expected):
    url = 'https://tds.gdex.ucar.edu/thredds/'+service+'/files/d094001/2020/prate.cdas1.202009.grb2'
    parsed = mod.parse_catalog_capture(capture('<a href="'+url+'">service</a>'))
    assert parsed['links'][0]['kind'] == expected


def test_actual_parent_service_metadata_is_cost_evidence_not_verified_native_identity():
    body = '''<h2>Dataset: prate.cdas1.202009.grb2</h2>
    <p>Catalog: /thredds/catalog/files/d094001/2020/catalog.html</p>
    <p>dataFormat GRIB-2 authority edu.ucar.rda featureType GRID</p>
    <p>dataSize 361338744 id files/d094001/2020/prate.cdas1.202009.grb2</p>
    <a href="/thredds/fileServer/files/d094001/2020/prate.cdas1.202009.grb2">HTTPServer</a>
    <a href="/thredds/iso/files/d094001/2020/prate.cdas1.202009.grb2">ISO</a>'''
    parsed = mod.parse_catalog_capture(capture(body, url=mod.NCEI_ROOTS['modern']))
    parent = parsed['advertised_parent_metadata']
    assert parent['name'] == 'prate.cdas1.202009.grb2'
    assert parent['declared_size_bytes'] == 361338744
    assert parent['declared_id'] == 'files/d094001/2020/prate.cdas1.202009.grb2'
    assert parent['declared_data_format'] == 'GRIB-2'
    assert not parent['native_object_identity_verified']
    assert parent['numerical_edition'] == parent['availability'] == 'UNKNOWN'
    candidates = mod.sourcefile_candidates(parsed, '2020-09-30')
    assert len(candidates) == 1 and candidates[0]['access'][0]['kind'] == 'advertised_native_parent'
