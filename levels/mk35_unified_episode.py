from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from ._mk_common import isolated_app_env, mkcfg, run as run_cmd, target, tool


REQUIRED_CHECKS = {
    "normal_entry_and_catalog", "v2_contract_separate_from_v1", "one_episode_adaptive_questions",
    "task_receipt_and_result_distinct", "task_and_result_replay_idempotent",
    "result_reassessment_to_second_exam", "signed_decision_correction_and_history",
    "private_versioned_dossier",
}


def classify(result: dict) -> tuple[str, dict]:
    if result["timed_out"]:
        return "INFRA_ERROR", result
    try:
        payload = json.loads((result.get("stdout_tail") or "").strip().splitlines()[-1])
        if not isinstance(payload, dict):
            payload = {}
    except (IndexError, ValueError, TypeError):
        payload = {}
    if result["exit_code"] == 3 and payload.get("missing_module"):
        return "BLOCKED", payload
    checks = payload.get("checks")
    if result["exit_code"] == 0 and isinstance(checks, list) and all(isinstance(x, str) for x in checks):
        missing = sorted(REQUIRED_CHECKS.difference(checks))
        if not missing:
            return "PASS", {"checks": sorted(REQUIRED_CHECKS), "scope": "local synthetic TestClient / SQLite"}
        return "FAIL", {"missing_checks": missing}
    return "FAIL", result


def run(cfg, report):
    check = "medikristal.unified_episode.runtime"
    if not mkcfg(cfg).get("require_unified_episode"):
        report.add(check, "SKIP", "runtime", "Unified episode is outside the configured legacy target profile.")
        return

    root = target(cfg)
    with tempfile.TemporaryDirectory(prefix="levelupdiag-mk-unified-") as td:
        env = isolated_app_env(root, Path(td))
        env["MEDIKRISTAL_AUTO_CREATE_SCHEMA"] = "1"
        env.pop("PYTHONOPTIMIZE", None)
        env["LEVELUPDIAG_MK_VERSION"] = mkcfg(cfg)["expected_version"]
        env["LEVELUPDIAG_EPISODE_VERSION"] = mkcfg(cfg).get("expected_episode_version", mkcfg(cfg)["expected_version"])
        env["LEVELUPDIAG_INTAKE_VERSION"] = mkcfg(cfg).get("expected_intake_version", "1.2.0")
        try:
            result = run_cmd(root, [sys.executable, str(tool(cfg) / "probes/unified_episode.py"), str(root)],
                             timeout=150, env=env)
        except OSError as error:
            report.add(check, "INFRA_ERROR", "runtime", "Could not start the local episode exercise.",
                       evidence={"error": str(error)})
            return
    verdict, evidence = classify(result)
    messages = {
        "PASS": "Unified episode completed on an isolated synthetic SQLite fixture.",
        "FAIL": "Unified episode did not produce the required behavioral evidence.",
        "BLOCKED": "The target's required Python runtime dependencies are unavailable.",
        "INFRA_ERROR": "The isolated episode exercise timed out.",
    }
    report.add(check, verdict, "runtime", messages[verdict], evidence=evidence)
