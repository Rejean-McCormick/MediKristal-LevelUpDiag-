import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from levels._mk_common import frontend_assets, isolated_app_env
from levels.mk35_unified_episode import REQUIRED_CHECKS, classify


class UnifiedEpisodeTests(unittest.TestCase):
    def test_fails_closed_if_one_check_is_missing(self):
        checks = sorted(REQUIRED_CHECKS)
        result = {"exit_code": 0, "timed_out": False, "stdout_tail": json.dumps({"checks": checks[:-1]})}
        self.assertEqual(classify(result), ("FAIL", {"missing_checks": [checks[-1]]}))
        result["stdout_tail"] = json.dumps({"checks": checks})
        self.assertEqual(classify(result)[0], "PASS")
        result["exit_code"] = 1
        self.assertEqual(classify(result)[0], "FAIL")
        result["exit_code"] = 0
        result["stdout_tail"] = "null"
        self.assertEqual(classify(result)[0], "FAIL")

    def test_dependency_missing_and_timeout_do_not_pass(self):
        result = {"exit_code": 3, "timed_out": False, "stdout_tail": '{"missing_module":"sqlalchemy"}'}
        self.assertEqual(classify(result)[0], "BLOCKED")
        result["timed_out"] = True
        self.assertEqual(classify(result)[0], "INFRA_ERROR")

    def test_app_tests_override_inherited_database_blob_root_and_local_demo(self):
        with tempfile.TemporaryDirectory() as td, patch.dict("os.environ", {
            "MEDIKRISTAL_DATABASE_URL": "postgresql://production.invalid/db",
            "MEDIKRISTAL_BLOB_DIR": "/private/blob-store",
            "MEDIKRISTAL_LOCAL_EPISODE_DEMO": "1",
        }):
            scratch = Path(td)
            env = isolated_app_env(scratch, scratch)
            self.assertEqual(env["MEDIKRISTAL_DATABASE_URL"], f"sqlite+pysqlite:///{(scratch / 'isolated.db').as_posix()}")
            self.assertEqual(Path(env["MEDIKRISTAL_BLOB_DIR"]), scratch / "blobs")
            self.assertEqual(env["MEDIKRISTAL_LOCAL_EPISODE_DEMO"], "0")

    def test_asset_checks_cover_unified_intake_and_preserve_legacy_profile(self):
        self.assertEqual(frontend_assets({}), ("index.html", "app.js", "styles.css"))
        assets = frontend_assets({"require_unified_episode": True})
        self.assertIn("intake-catalog.json", assets)
        self.assertIn("episodes.js", assets)


if __name__ == "__main__":
    unittest.main()
