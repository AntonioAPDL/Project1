"""Dated listings remain distinct from original-edition/source qualification."""
import copy
import importlib.util
from http.client import IncompleteRead
import io
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
loader = importlib.util.spec_from_file_location("era5_archive", ROOT / "scripts/qualify_era5_historical_archive.py")
mod = importlib.util.module_from_spec(loader)
loader.loader.exec_module(mod)


def spec(tmp_path, **updates):
    value = json.loads((ROOT / "config/era5_historical_archive_20261207.json").read_text())
    value.update(updates)
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(value))
    return path, value


def listing(kind="soil", modern=False, archive="2019-07-05"):
    names = (["e5.oper.an.sfc.128_039_swvl1.ll025sc.1993010100_1993013123.nc",
              "e5.oper.an.sfc.128_040_swvl2.ll025sc.1993010100_1993013123.nc"] if kind == "soil" else
             ["e5.oper.fc.sfc.meanflux.235_055_mtpr.ll025sc.1993010106_1993011606.nc",
              "e5.oper.fc.sfc.meanflux.235_055_mtpr.ll025sc.1993011606_1993020106.nc"])
    heading = "1993 ERA5 atmospheric surface " + ("analysis" if kind == "soil" else "forecast (mean rates or fluxes)")
    rows = []
    for name in names:
        if modern:
            rows.extend([f"<tr><td>{name}</td></tr>",
                         f"<tr><td><dl><dt>Date Archived</dt><dd>{archive}</dd></dl></td></tr>"])
        else:
            rows.append(f"<tr><td>{name}</td><td>{archive}</td></tr>")
    return (f"<html><h2>{heading}</h2><table><tr><th>File Name</th><th>Date Archived</th></tr>"
            + "".join(rows) + "</table></html>").encode()


def test_committed_spec_plans_only_bounded_metadata_and_no_adoption(tmp_path):
    path, value = spec(tmp_path)
    read = mod.read_spec(path)
    jobs = mod.tasks(read)
    assert len(jobs) == 58
    assert len({j["url"] for j in jobs}) == 58
    assert all(not read[k] for k in mod.GUARDS)
    assert all(mod.validate_url(j["url"]) for j in jobs)


@pytest.mark.parametrize("key,value", [("max_body_bytes", True), ("total_body_bytes_cap", 200000001),
    ("years", [1993, 1993]), ("years", [1992]), ("years", [2020, 1993]),
    ("workers", True), ("retries", 1), ("source_recipe_adopted", 1),
    ("proposed_history_end_approved", True), ("historical_edition_identity_proven", True),
    ("model_fitting_authorized", True), ("earliest_information_cutoff_utc", "2021-01-24T00:00:00+00:00")])
def test_invalid_or_promoted_config_fails_before_network(tmp_path, key, value):
    path, _ = spec(tmp_path, **{key: value})
    with pytest.raises(ValueError):
        mod.read_spec(path)


@pytest.mark.parametrize("url", ["http://gdex.ucar.edu/datasets/d633000/filelist/199329/",
    "https://gdex.ucar.edu.evil.invalid/datasets/d633000/filelist/199329/",
    "https://user:secret@gdex.ucar.edu/datasets/d633000/filelist/199329/",
    "https://gdex.ucar.edu/datasets/d633000/filelist/199329/?download=1",
    "https://gdex.ucar.edu/datasets/d633000/filelist/199329/../data.nc",
    "https://gdex.ucar.edu/datasets/d633001/filelist/199329/",
    "https://gdex.ucar.edu/datasets/d633000/filelist/202129/",
    "https://gdex.ucar.edu/datasets/d633000/filelist/199329/#x"])
def test_url_permissions_are_narrow(url):
    with pytest.raises(ValueError):
        mod.validate_url(url)


@pytest.mark.parametrize("modern", [False, True])
@pytest.mark.parametrize("kind,group", [("soil", 29), ("rain", 37)])
def test_parse_native_date_and_grid_without_proving_identity(tmp_path, modern, kind, group):
    _, value = spec(tmp_path)
    rows = mod.parse_listing(listing(kind, modern), f"{mod.ROOT}1993{group}/", value)
    assert len(rows) == 2
    assert all(r["archived_before_earliest_cutoff"] for r in rows)
    assert all(r["grid_token"] == "ll025sc" for r in rows)
    assert all(not r["original_edition_identity_proven"] for r in rows)
    assert all(not r["native_units_verified"] for r in rows)
    assert all(not r["replacement_notice_overlap_reviewed"] for r in rows)


def test_postcutoff_archive_date_is_visible_not_adopted(tmp_path):
    _, value = spec(tmp_path)
    rows = mod.parse_listing(listing(archive="2021-02-03"), f"{mod.ROOT}199329/", value)
    assert not any(r["archived_before_earliest_cutoff"] for r in rows)
    report = mod.summarize(rows, value)
    assert not report["dated_listing_coverage_complete"]
    assert not report["source_recipe_adopted"]


@pytest.mark.parametrize("before,after", [(b"ll025sc", b"ll050sc"),
    (b"039_swvl1", b"040_swvl1"), (b"1993013123", b"1993013023"),
    (b"1993010100", b"1993010200"), (b"2019-07-05", b"invalid"),
    (b"ERA5 atmospheric", b"ERA5-Land atmospheric"),
    (b"e5.oper.an", b"e5.moda.an")])
def test_wrong_parameter_grid_time_or_edition_is_unresolved(tmp_path, before, after):
    _, value = spec(tmp_path)
    with pytest.raises(ValueError):
        mod.parse_listing(listing().replace(before, after), f"{mod.ROOT}199329/", value)


def test_next_files_date_never_fills_missing_previous_date(tmp_path):
    _, value = spec(tmp_path)
    body = listing(modern=True).replace(b"<dd>2019-07-05</dd>", b"<dd>unknown</dd>", 1)
    with pytest.raises(ValueError):
        mod.parse_listing(body, f"{mod.ROOT}199329/", value)


def test_complete_listing_coverage_does_not_mean_qualified_source(tmp_path):
    _, value = spec(tmp_path, proposed_history_end="1993-01-25", years=[1993])
    rows = mod.parse_listing(listing(), f"{mod.ROOT}199329/", value)
    rows += mod.parse_listing(listing("rain"), f"{mod.ROOT}199337/", value)
    rows.append({"boundary_carry_in": True, "archived_before_earliest_cutoff": True,
                 "overlaps_proposed_history": False})
    report = mod.summarize(rows, value)
    assert report["dated_listing_coverage_complete"]
    assert not any(report[k] for k in ("historical_edition_identity_proven", "source_recipe_adopted",
        "publication_time_reconstruction_complete", "physical_compatibility_qualified"))


class Response(io.BytesIO):
    status = 200
    def __init__(self, url, body=b"<html>metadata</html>", status=200, kind="text/html"):
        super().__init__(body)
        self.url = url
        self.status = status
        self.headers = {"Content-Type": kind, "Content-Length": str(len(body))}


def test_capture_freezes_inputs_and_refuses_overwrite(tmp_path):
    path, value = spec(tmp_path, years=[1993])
    output = tmp_path / "capture"
    result = mod.capture(path, output, lambda req, **kw: Response(req.full_url))
    assert result["complete"] and len(result["sources"]) == 4
    assert (output / "capture_historical_source_metadata.py").exists()
    assert not result["source_recipe_adopted"] and not result["model_fitting_authorized"]
    with pytest.raises(FileExistsError):
        mod.capture(path, output, lambda *args, **kwargs: pytest.fail("network"))


def test_body_caps_charge_truncated_failures_and_skip_remaining(tmp_path):
    path, _ = spec(tmp_path, years=[1993], max_body_bytes=40, total_body_bytes_cap=65)
    calls = []
    def opener(req, **kw):
        calls.append(req.full_url)
        return Response(req.full_url, b"x" * 100)
    result = mod.capture(path, tmp_path / "capture", opener)
    assert len(calls) == 2 and result["body_budget_charged_bytes"] == 65
    assert not result["complete"]
    assert result["sources"][-1]["outcome"] == "not_requested"


def test_unknown_partial_read_charges_limit_and_keeps_progress(tmp_path):
    path, _ = spec(tmp_path, years=[1993], max_body_bytes=40, total_body_bytes_cap=40)
    class Broken(Response):
        def read(self, size=-1):
            raise TimeoutError("unknown transport consumption")
    result = mod.capture(path, tmp_path / "capture", lambda req, **kw: Broken(req.full_url))
    assert result["body_budget_charged_bytes"] == 40
    assert result["sources"][0]["error_type"] == "TimeoutError"
    assert result["sources"][1]["outcome"] == "not_requested"


def test_interrupt_saves_current_attempt_and_conservative_charge(tmp_path):
    path, _ = spec(tmp_path, years=[1993], max_body_bytes=40, total_body_bytes_cap=40)
    class Interrupted(Response):
        def read(self, size=-1):
            raise KeyboardInterrupt()
    output = tmp_path / "capture"
    with pytest.raises(KeyboardInterrupt):
        mod.capture(path, output, lambda req, **kw: Interrupted(req.full_url))
    result = json.loads((output / "receipt.json").read_text())
    assert result["interrupted"] and not result["complete"]
    assert len(result["sources"]) == 1 and result["body_budget_charged_bytes"] == 40


@pytest.mark.parametrize("status", [302, 403, 500])
def test_http_failures_retain_diagnostic_but_never_qualify(tmp_path, status):
    path, _ = spec(tmp_path, years=[1993])
    def opener(req, **kw):
        raise HTTPError(req.full_url, status, "test", {"Content-Type": "text/html"}, io.BytesIO(b"<html>failure</html>"))
    result = mod.capture(path, tmp_path / "capture", opener)
    assert not result["complete"]
    assert all(row["status"] == status and row["outcome"] == "unresolved" for row in result["sources"])


def test_offline_replay_checks_content_identity_and_directory(tmp_path):
    path, value = spec(tmp_path, years=[1993])
    root = tmp_path / "capture"
    mod.capture(path, root, lambda req, **kw: Response(req.full_url,
        listing("rain" if "37/" in req.full_url else "soil")))
    result = mod.replay(root, value, tmp_path / "inventory")
    assert result["summary"]["listed_files"] == 4
    assert not result["summary"]["historical_edition_identity_proven"]
    (root / "era5_1993_29.response").write_text("tampered")
    with pytest.raises(ValueError, match="identity mismatch"):
        mod.replay(root, value, tmp_path / "bad_inventory")
    assert not (tmp_path / "bad_inventory").exists()


def test_symlinked_evidence_is_rejected(tmp_path):
    path, value = spec(tmp_path, years=[1993])
    root = tmp_path / "capture"
    mod.capture(path, root, lambda req, **kw: Response(req.full_url, listing()))
    original = root / "era5_1993_29.response"
    outside = tmp_path / "outside.html"
    original.rename(outside)
    original.symlink_to(outside)
    with pytest.raises(ValueError, match="escaped"):
        mod.replay(root, value, tmp_path / "bad_inventory")


@pytest.mark.parametrize("url", [
    f"{mod.ROOT}199229/?" + urlencode({"filter_wfile": mod.CARRY_FILTER}),
    f"{mod.ROOT}199237/?" + urlencode({"filter_wfile": "mtpr"}),
    f"{mod.ROOT}199237/?" + urlencode({"filter_wfile": "mtpr.ll025sc.1992111606"}),
    f"{mod.ROOT}199329/?" + urlencode({"filter_wfile": "swvl", "download": "1"})])
def test_carry_in_cannot_expand_to_other_1992_months_or_variables(url):
    with pytest.raises(ValueError):
        mod.validate_url(url)


def test_specific_carry_in_is_separate_from_1993_history(tmp_path):
    _, value = spec(tmp_path)
    name = "e5.oper.fc.sfc.meanflux.235_055_mtpr.ll025sc.1992121606_1993010106.nc"
    body = ("<h2>1992 ERA5 atmospheric surface forecast (mean rates or fluxes)</h2>"
            "<table><tr><th>Date Archived</th></tr><tr><td>" + name +
            "</td><td>2019-07-05</td></tr></table>").encode()
    url = f"{mod.ROOT}199237/?" + urlencode({"filter_wfile": mod.CARRY_FILTER})
    rows = mod.parse_listing(body, url, value)
    assert len(rows) == 1 and rows[0]["boundary_carry_in"]
    assert not rows[0]["overlaps_proposed_history"]
    assert not rows[0]["precipitation_rate_interval_conversion_verified"]
    assert not rows[0]["model_valid_times_verified"]


def replacement_notice_fixture(relevant_year=1983, omit_last=False):
    rows = []
    for index in range(1, 206 if omit_last else 207):
        year = relevant_year if index == 1 else 1980
        variable = "volumetric soil water layer 1" if index == 1 else "temperature"
        rows.append(f"<tr><td>ERA5 reanalysis single levels</td><td>ds633.0</td><td>{index}</td>"
                    f"<td>{year}</td><td>01</td><td>01</td><td>12:00</td><td>-</td>"
                    f"<td>{variable}</td><td>123</td></tr>")
    return ("<h2>Data Corruption of 206 NCAR RDA ERA5 Grids</h2><table>" + "".join(rows) + "</table>").encode()


@pytest.mark.parametrize("year,overlaps", [(1983, 0), (1993, 1), (2021, 0)])
def test_known_notice_distinguishes_overlap_from_complete_version_history(tmp_path, year, overlaps):
    _, value = spec(tmp_path)
    result = mod.review_replacement_notice(replacement_notice_fixture(year), value)
    assert result["reviewed_grids"] == 206
    assert len(result["selected_variable_events_within_proposed_history"]) == overlaps
    assert result["specific_2021_notice_review_complete"]
    assert not result["all_replacement_history_proven_complete"]
    assert not result["historical_edition_identity_proven"]


def test_incomplete_replacement_notice_cannot_clear_known_notice(tmp_path):
    _, value = spec(tmp_path)
    with pytest.raises(ValueError, match="complete set"):
        mod.review_replacement_notice(replacement_notice_fixture(omit_last=True), value)


def test_replay_rejects_tampered_frozen_specification_before_analysis(tmp_path):
    path, value = spec(tmp_path, years=[1993])
    root = tmp_path / "capture"
    mod.capture(path, root, lambda req, **kw: Response(req.full_url, listing()))
    frozen = json.loads((root / "specification.json").read_text())
    frozen["proposed_history_end"] = "2020-10-25"
    (root / "specification.json").write_text(json.dumps(frozen))
    output = tmp_path / "analysis"
    with pytest.raises(ValueError, match="Frozen specification identity mismatch"):
        mod.replay(root, value, output)
    assert not output.exists()


@pytest.mark.parametrize("change", ["boundary", "years"])
def test_replay_rejects_valid_external_scope_changes(tmp_path, change):
    path, value = spec(tmp_path, years=[1993])
    root = tmp_path / "capture"
    mod.capture(path, root, lambda req, **kw: Response(req.full_url, listing()))
    changed = copy.deepcopy(value)
    if change == "boundary":
        changed["proposed_history_end"] = "2020-10-25"
    else:
        changed["years"] = [1993, 1994]
    # Both alternatives remain valid bounded configurations; neither is the
    # one executed during this capture and therefore neither may relabel it.
    assert mod.read_spec(path, json.dumps(changed).encode()) == changed
    output = tmp_path / "analysis"
    with pytest.raises(ValueError, match="differs from the frozen"):
        mod.replay(root, changed, output)
    assert not output.exists()


def test_replay_freezes_current_parser_and_helper_with_recorded_hashes(tmp_path):
    path, value = spec(tmp_path, years=[1993])
    root = tmp_path / "capture"
    mod.capture(path, root, lambda req, **kw: Response(req.full_url,
        listing("rain" if "37/" in req.full_url else "soil")))
    output = tmp_path / "analysis"
    result = mod.replay(root, value, output)
    assert result["schema_version"] == 2
    assert result["frozen_specification"] == mod.digest((root / "specification.json").read_bytes())
    assert set(result["analysis_source_files"]) == {"analysis_source.py", "capture_historical_source_metadata.py"}
    for name, identity in result["analysis_source_files"].items():
        assert mod.digest((output / name).read_bytes()) == identity
    assert (output / "analysis_source.py").read_bytes() == Path(mod.__file__).read_bytes()


def test_notice_review_cannot_relabel_the_historical_boundary(tmp_path):
    path, value = spec(tmp_path, years=[1993])
    root = tmp_path / "capture"
    mod.capture(path, root, lambda req, **kw: Response(req.full_url, listing()))
    changed = copy.deepcopy(value)
    changed["proposed_history_end"] = "2020-10-25"
    with pytest.raises(ValueError, match="differs from the frozen"):
        mod.notice_review(root, changed, tmp_path / "review")
    assert not (tmp_path / "review").exists()
