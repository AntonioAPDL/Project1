"""Scientific time-bin and retrieval-safety tests, without network access."""
import csv
import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "origin_bundle_gefs.py"
SPEC = importlib.util.spec_from_file_location("origin_bundle_gefs", MODULE_PATH)
gefs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gefs)
CACHE_SPEC = importlib.util.spec_from_file_location("origin_bundle_gefs_cache", MODULE_PATH.with_name("origin_bundle_gefs_cache.py"))
cache = importlib.util.module_from_spec(CACHE_SPEC)
CACHE_SPEC.loader.exec_module(cache)
MIGRATE_SPEC = importlib.util.spec_from_file_location("origin_bundle_gefs_migrate", MODULE_PATH.with_name("origin_bundle_gefs_migrate.py"))
migrate = importlib.util.module_from_spec(MIGRATE_SPEC)
MIGRATE_SPEC.loader.exec_module(migrate)


def synthetic_records(member_count=1, maximum=696):
    rows = []
    for member in range(member_count):
        for lead in gefs.native_leads(maximum):
            rows.append({"member": member, "lead_hours": lead, "short_name": "SOILW",
                         "value": lead / 1000, "start_step_hours": lead, "end_step_hours": lead})
            if lead and lead % 6 == 0:
                rows.append({"member": member, "lead_hours": lead, "short_name": "APCP",
                             "value": 6.0, "start_step_hours": lead - 6, "end_step_hours": lead})
    return rows


class DailyContractTests(unittest.TestCase):
    def test_common_sixhour_sampling_and_preserved_legacy_contract(self):
        leads = gefs.native_leads()
        self.assertEqual(len(leads), 117)
        self.assertNotIn(237, leads)
        self.assertIn(240, leads)
        self.assertNotIn(243, leads)
        self.assertIn(246, leads)
        self.assertEqual(leads[-1], 696)
        legacy = gefs.legacy_native_leads()
        self.assertEqual(len(legacy), 181)
        self.assertIn(237, legacy)
        self.assertEqual(legacy[-1], 840)

    def test_future_target_calendar_date_uses_hours_24_to_48(self):
        result = gefs.aggregate_daily(synthetic_records(), "2021-01-23", member_count=1)
        first = result[0]
        self.assertEqual(first["target_date"], "2021-01-24")
        self.assertEqual(first["interval_start_utc"], "2021-01-24T00:00:00Z")
        self.assertEqual(first["interval_end_utc"], "2021-01-25T00:00:00Z")
        self.assertEqual(first["precip_mm"], 24.0)
        self.assertAlmostEqual(first["soil_m3_m3"], sum(range(30, 49, 6)) / 4 / 1000)

    def test_last_target_requires_lead_696_not_672(self):
        result = gefs.aggregate_daily(synthetic_records(), "2022-12-25", member_count=1)
        self.assertEqual(len(result), 28)
        self.assertEqual(result[-1]["target_date"], "2023-01-22")
        self.assertEqual(result[-1]["interval_end_utc"], "2023-01-23T00:00:00Z")
        self.assertEqual(result[-1]["native_soil_samples"], 4)
        with self.assertRaisesRegex(ValueError, "Incomplete native coverage"):
            gefs.aggregate_daily(synthetic_records(maximum=672), "2022-12-25", member_count=1)

    def test_soil_resolution_change_does_not_change_daily_units(self):
        rows = synthetic_records()
        for row in rows:
            if row["short_name"] == "SOILW":
                row["value"] = 0.35
        output = gefs.aggregate_daily(rows, "2021-01-23", member_count=1)
        self.assertEqual(output[8]["native_soil_samples"], 4)
        self.assertEqual(output[9]["native_soil_samples"], 4)
        for day in output:
            self.assertAlmostEqual(day["soil_m3_m3"], 0.35)

    def test_refuse_overlapping_accumulations(self):
        rows = synthetic_records()
        next(row for row in rows if row["short_name"] == "APCP" and row["lead_hours"] == 30)["start_step_hours"] = 0
        with self.assertRaisesRegex(ValueError, "overlap or leave a gap"):
            gefs.aggregate_daily(rows, "2021-01-23", member_count=1)

    def test_refuse_missing_ensemble_member(self):
        with self.assertRaisesRegex(ValueError, "Incomplete native coverage"):
            gefs.aggregate_daily(synthetic_records(), "2021-01-23", member_count=2)

    def test_refuse_duplicate_native_record(self):
        rows = synthetic_records()
        rows.append(dict(rows[0]))
        with self.assertRaisesRegex(ValueError, "Duplicate GEFS native record"):
            gefs.aggregate_daily(rows, "2021-01-23", member_count=1)

    def test_six_hour_accumulations_do_not_sum_odd_three_hour_endpoints(self):
        text = ("1:0:d=2021012300:SOILW:0-0.1 m below ground:3 hour fcst:\n"
                "2:100:d=2021012300:APCP:surface:0-3 hour acc fcst:\n"
                "3:200:d=2021012300:OTHER:surface:3 hour fcst:\n")
        entries = gefs.parse_idx(text)
        self.assertEqual([row["short_name"] for row in gefs.select_ranges(entries, 3)], ["SOILW"])
        self.assertEqual([row["short_name"] for row in gefs.select_ranges(entries, 6)], ["SOILW", "APCP"])
        self.assertEqual(gefs.select_ranges(entries, 6)[1]["end"], 199)

    def test_grid_ensemble_request_contract(self):
        self.assertIn("gec00.t00z", gefs.object_url("2021-01-23", 0, 0))
        self.assertIn("gep30.t00z", gefs.object_url("2021-01-23", 30, 696))
        with self.assertRaises(ValueError):
            gefs.object_url("2021-01-23", 31, 696)
        with self.assertRaises(ValueError):
            gefs.object_url("2021-01-23", 0, 243)


class ProvenanceTests(unittest.TestCase):
    def test_range_server_cannot_trigger_global_file_download(self):
        class Response:
            status_code = 200
            headers = {}
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def raise_for_status(self): return None
            def iter_content(self, size):
                raise AssertionError("Global response body must never be read")
        with patch.object(gefs, "session") as session:
            session.return_value.get.return_value = Response()
            with self.assertRaisesRegex(ValueError, "refusing global download"):
                gefs.fetch("https://example.test/grib", gefs.TransferBudget(1000), 100, 109, retries=1)

    def test_range_truncation_is_refused(self):
        class Response:
            status_code = 206
            headers = {"Content-Range": "bytes 100-109/1000"}
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def raise_for_status(self): return None
            def iter_content(self, size): return iter([b"short"])
        with patch.object(gefs, "session") as session:
            session.return_value.get.return_value = Response()
            with self.assertRaisesRegex(ValueError, "Truncated"):
                gefs.fetch("https://example.test/grib", gefs.TransferBudget(1000), 100, 109, retries=1)

    def test_exhausted_resume_budget_starts_no_request(self):
        budget = gefs.TransferBudget(1)
        budget.record(1)
        with patch.object(gefs, "session") as session:
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                gefs.fetch("https://example.test/grib", budget, 100, 109, retries=1)
            session.assert_not_called()

    def test_ledger_refuses_changed_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "native.sqlite"
            conn = gefs.open_ledger(path, {"origins": ["2021-01-23"]})
            conn.close()
            with self.assertRaisesRegex(ValueError, "configuration differs"):
                gefs.open_ledger(path, {"origins": ["2022-01-23"]})

    def test_origin_list_refuses_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "origins.txt"
            path.write_text("2021-01-23\n2021-01-23\n")
            with self.assertRaisesRegex(ValueError, "Duplicate origins"):
                gefs.read_origins(path)

    def test_plan_accounts_for_all_index_and_message_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "origins.txt"
            path.write_text("2021-01-23\n")
            result = gefs.plan(path)
            self.assertEqual(result["file_count"], 31 * 117)
            self.assertEqual(result["precip_messages"], 31 * 116)
            self.assertEqual(result["get_requests_without_retries"], 31 * (117 * 2 + 116))

    def test_final_grib_message_is_refused_without_length(self):
        entries = gefs.parse_idx("1:0:d=2021012300:SOILW:0-0.1 m below ground:0 hour fcst:\n")
        with self.assertRaisesRegex(ValueError, "object HEAD"):
            gefs.select_ranges(entries, 0)

    def test_transfer_budget_stops_excess_bytes(self):
        budget = gefs.TransferBudget(10)
        budget.record(8)
        with self.assertRaisesRegex(RuntimeError, "budget exceeded"):
            budget.record(3)

    def test_transfer_budget_is_cumulative_across_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "transfer.ledger"
            first = gefs.TransferBudget(10, path)
            first.record(8)
            first.sync()
            resumed = gefs.TransferBudget(10, path)
            self.assertEqual(resumed.bytes, 8)
            resumed.record(2)
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                resumed.assert_available()


class ExistingCacheTests(unittest.TestCase):
    def test_interval_metadata_checked_for_requested_member(self):
        index = b"1:0:d=2021012300:APCP:surface:24-30 hour acc fcst:ENS=+7\n2:100:d=2021012300:X:surface:30 hour fcst:\n"
        with patch.object(cache.gefs, "fetch", return_value=(index, {"etag": "example", "last_modified": None})) as fetch:
            result = cache.fetch_interval(("2021-01-23", 7, 30), gefs.TransferBudget(1000))
        self.assertIn("gep07", fetch.call_args.args[0])
        self.assertEqual(result["start_step_hours"], 24)
        self.assertEqual(result["end_step_hours"], 30)

    def test_overlapping_cached_interval_is_refused(self):
        index = b"1:0:d=2021012300:APCP:surface:0-30 hour acc fcst:ENS=+7\n2:100:d=2021012300:X:surface:30 hour fcst:\n"
        with patch.object(cache.gefs, "fetch", return_value=(index, {"etag": "example", "last_modified": None})):
            with self.assertRaisesRegex(ValueError, "Unexpected APCP accumulation"):
                cache.fetch_interval(("2021-01-23", 7, 30), gefs.TransferBudget(1000))

    def test_cached_values_are_reused_and_not_mutated(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "members.csv"
            rows = [{"lead_hours": str(lead), **{f"member_{m:02d}": 0.25 for m in range(31)}}
                    for lead in [6, 9, 12]]
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            before = path.read_bytes()
            catalog = [{"init_date": "2021-01-23", "short_name": variable, "level_descriptor": level,
                        "file_path": str(path), "units": units}
                       for variable, level, units in [("APCP", "surface", "kg m**-2"),
                                                      ("SOILW", "0-0.1 m below ground", "Proportion")]]
            metadata = {(m, lead): {"start_step_hours": lead - 6, "end_step_hours": lead}
                        for m in range(31) for lead in [6, 12]}
            result = cache.build_cached_records("2021-01-23", catalog, metadata)
            precip = [row for row in result if row["short_name"] == "APCP"]
            self.assertEqual(len(precip), 31 * 2)
            self.assertTrue(all(row["lead_hours"] != 9 for row in precip))
            self.assertEqual(path.read_bytes(), before)
            self.assertTrue(all(row["value"] == 0.25 for row in result))


class MigrationTests(unittest.TestCase):
    def valid_payload(self):
        rows = []
        for variable in ["SOILW", "APCP"]:
            rows.append({"origin": "2021-02-22", "member": 1, "lead_hours": 6,
                         "cycle_hour_utc": 0, "short_name": variable, "value": 0.3,
                         "object_url": gefs.object_url("2021-02-22", 1, 6),
                         "grib_data_date": 20210222, "grib_data_time": 0,
                         "grib_perturbation_number": 1, "selected_cell_lat": 37.0,
                         "selected_cell_lon_0_360": 238.0,
                         "step_type": "instant" if variable == "SOILW" else "accum",
                         "units": "Proportion" if variable == "SOILW" else "kg m**-2",
                         "start_step_hours": 6 if variable == "SOILW" else 0,
                         "end_step_hours": 6, "message_sha256": "a" * 64,
                         "index_sha256": "b" * 64})
        return {"rows": rows}

    def test_valid_old_payload_retains_values(self):
        payload = self.valid_payload()
        self.assertEqual(migrate.validate_payload("2021-02-22", 1, 6, json.dumps(payload)), 2)
        self.assertEqual(payload["rows"][0]["value"], 0.3)

    def test_migration_rejects_mismatched_grib_member(self):
        payload = self.valid_payload()
        payload["rows"][0]["grib_perturbation_number"] = 0
        with self.assertRaisesRegex(ValueError, "GRIB identity mismatch"):
            migrate.validate_payload("2021-02-22", 1, 6, json.dumps(payload))

    def test_migration_rejects_mismatched_cell(self):
        payload = self.valid_payload()
        payload["rows"][0]["selected_cell_lat"] = 37.5
        with self.assertRaisesRegex(ValueError, "selected cell differs"):
            migrate.validate_payload("2021-02-22", 1, 6, json.dumps(payload))

    def test_migration_rejects_missing_message_identity(self):
        payload = self.valid_payload()
        payload["rows"][0]["message_sha256"] = ""
        with self.assertRaisesRegex(ValueError, "message/index hash"):
            migrate.validate_payload("2021-02-22", 1, 6, json.dumps(payload))


if __name__ == "__main__":
    unittest.main()
