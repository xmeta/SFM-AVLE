import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import io

from research.lojban_tavi import local_information_gpu_search_admission as s


def fixture():
    staged = ["llama-server"]
    prior = {
        "schema": "E1-PARTIAL-FLAT-ADMISSION/1", "status": "BLOCKED",
        "partial_flat_only": True, "fixed_gguf_contract_bound": True,
        "gpu_startup_count": 0, "evaluation_posts": 0,
        "actual_server_context_equivalence": None, "actual_observed_cost": None,
        "frontier_status": "INCOMPLETE", "fidelity_constrained_front": None,
        "descriptive_front": None, "offline_blockers": ["flat-independent-placement", "initial-resources"],
        "partial_flat": {"verified_names": staged}, "layout_inventory_sha256": "1"*64,
        "provider_record_sha256": "2"*64,
        "actual_flat_direct_dependency_rows": [
            {"consumer": "llama-server", "needed": "libc.so.6", "status": "HOST-PROPOSED-NONISOLATED"},
            {"consumer": "llama-server", "needed": "libllama-server-impl.so", "status": "LOCAL-NOT-PLACED"}],
    }
    for k in ("physical_isolation_verified", "model_independent_placement_verified",
              "actual_target_gguf_metadata_verified", "actual_loader_verified", "actual_cuda_abi_verified",
              "actual_runtime_identity_verified", "actual_stability_verified", "readiness_verified",
              "startup_authorized", "evaluation_posts_authorized"):
        prior[k] = False
    boundary = {"actual_loader_verified": False, "abi_verified": False,
                "startup_authorized": False, "evaluation_posts": 0}
    hosts = {**boundary, "schema": "E1-HOST-SEARCH-OBSERVATION/1",
             "fallback_credit": False, "search_precedence_verified": False,
             "elf_logical_read_bytes": 100, "interpreter": {
                 "alias_status": "PINNED-CANONICAL-ALIAS", "canonical_stat_matched": True,
                 "provider_id": "ld-linux-x86-64.so.2"},
             "providers": [{"name": name, "provider_id": name, "cache_entry_count": 1,
                            "entries": [{"alias_status": "PINNED-CANONICAL-ALIAS"}]}
                           for name in sorted(s.host.loader.HOST_NAMES)]}
    missing = {**boundary, "schema": "E1-MISSING-DEPENDENCIES/1",
               "actual_flat_placement_verified": False, "direct_closure_verified": False,
               "inventory_sha256": "1"*64, "provider_sha256": "2"*64, "staged_names": staged,
               "required_local_names": ["libllama-server-impl.so", "llama-server"],
               "required_host_names": ["libc.so.6"],
               "missing_names": ["libllama-server-impl.so"], "missing_over_file_cap": ["libllama-server-impl.so"],
               "rows": [{"name": "libllama-server-impl.so", "pin_match": True}],
               "total_elf_metadata_bytes": 200}
    rel = {**boundary, "schema": "E1-RELOCATION-SURFACE/1", "relocation_applied": False,
           "symbol_resolution_verified": False, "observed_file_count": 1, "distinct_content_count": 1,
           "logical_read_bytes": 300, "rows": [{
               "name": "llama-server", "content_sha256": "3"*64, "interpreter": "FIXED-X86-64-ALIAS",
               "rela_count": 4, "undefined_referenced_symbols": 2,
               "versioned_undefined_referenced_symbols": 1, "unversioned_undefined_referenced_symbols": 1,
               "weak_undefined_referenced_symbols": 1}]}
    return prior, hosts, missing, rel


class SearchAdmissionTest(unittest.TestCase):
    def test_refines_only(self):
        prior, hosts, missing, rel = fixture()
        result = s.combine(prior, hosts, missing, rel)
        self.assertEqual(result["offline_blockers"], prior["offline_blockers"])
        self.assertEqual(result["actual_flat_direct_dependency_rows"], prior["actual_flat_direct_dependency_rows"])
        self.assertEqual(result["actual_flat_search_evidence_counts"], {
            "SINGLE-CACHE-ALIAS-OBSERVED-NONISOLATED": 1, "AUTHENTICATED-MISSING-OVER-FILE-CAP": 1})
        self.assertTrue(result["interpreter_alias_consistent_at_observation"])
        self.assertEqual(result["new_elf_metadata_read_bytes"], 600)
        self.assertEqual(result["new_payload_bytes_written"], 0)
        self.assertFalse(result["actual_loader_verified"])
        self.assertFalse(result["startup_authorized"])
        self.assertIsNone(result["actual_observed_cost"])

    def test_alias_unknown_not_fallback(self):
        prior, hosts, missing, rel = fixture()
        row = next(x for x in hosts["providers"] if x["name"] == "libc.so.6")
        row["entries"].append(copy.deepcopy(row["entries"][0]))
        row["cache_entry_count"] = 2
        hosts["interpreter"]["alias_status"] = "UNVERIFIED-ALIAS"
        result = s.combine(prior, hosts, missing, rel)
        self.assertEqual(result["actual_flat_search_evidence_counts"]["HOST-CACHE-SELECTION-UNVERIFIED"], 1)
        self.assertFalse(result["interpreter_alias_consistent_at_observation"])
        self.assertFalse(result["host_search"]["fallback_credit"])

    def test_pins_and_execution_boundary(self):
        for i, key, value in ((0, "startup_authorized", True), (1, "fallback_credit", True),
                              (2, "provider_sha256", "0"*64), (3, "symbol_resolution_verified", True),
                              (3, "distinct_content_count", 2)):
            args = fixture()
            args[i][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                s.combine(*args)

    def test_missing_graph_cannot_omit_actual_staged_edge(self):
        prior, hosts, missing, rel = fixture()
        missing["missing_names"] = []
        missing["rows"] = []
        missing["required_local_names"] = ["llama-server"]
        with self.assertRaisesRegex(ValueError, "actual staged dependency"):
            s.combine(prior, hosts, missing, rel)
        local = {"llama-server", "libllama-server-impl.so"}
        host_names = {"libc.so.6"}
        adjacency = {"llama-server": [{"needed": "libc.so.6"},
                                      {"needed": "libllama-server-impl.so"}]}
        s.validate_required_staged_edges(prior, local, host_names, adjacency)
        adjacency["llama-server"].pop()
        with self.assertRaisesRegex(ValueError, "proposed/actual staged dependency mismatch"):
            s.validate_required_staged_edges(prior, local, host_names, adjacency)

    def test_cli_bad_pin_safe_failure(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"config.json"
            path.write_bytes(b"{}")
            stdout = io.StringIO()
            with patch("sys.argv", ["admission", "--config", str(path), "--config-sha256", "0"*64]), redirect_stdout(stdout):
                self.assertEqual(s.main(), 2)
            self.assertNotIn(str(path), stdout.getvalue())
            result = s.r.strict_json(stdout.getvalue())
            self.assertEqual(result["schema"], "E1-SEARCH-ADMISSION-FAILURE/1")
            self.assertFalse(result["startup_authorized"])
            self.assertEqual(path.read_bytes(), b"{}")
