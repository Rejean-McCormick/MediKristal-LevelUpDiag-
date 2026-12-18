"""Independent, local TestClient exercise of the MediKristal unified episode."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from uuid import uuid4


INTAKES = "/api/v2/intake/episodes"
LEGACY_ANSWERS = (("alarm", "absent"), ("discomfort", "present"), ("itch", "absent"))
ANSWERS = (("alarm", "absent"), ("belly_cue", "present"), ("belly_repeat", "absent"), ("cough_cue", "absent"))


def exercise(client, drain, validate):
    completed = []
    headers = {"Authorization": "Bearer test-all"}

    def get(path, status=200, *, authenticated=True):
        response = client.get(path, headers=headers if authenticated else {})
        assert response.status_code == status, f"GET returned {response.status_code}, expected {status}"
        return response

    def write(path, revision=None, payload=None, status=200, *, key=None):
        request_headers = {**headers, "Idempotency-Key": key or str(uuid4())}
        if revision is not None:
            request_headers["If-Match"] = f'"{revision}"'
        response = client.post(path, headers=request_headers, json=payload)
        assert response.status_code == status, f"POST returned {response.status_code}, expected {status}"
        return response.json()

    episode_page = get("/episodes")
    assert "/intake.js" in episode_page.text, "normal episode entry does not load intake"
    assert "/episodes.js" in get("/episodes?atelier=1").text, "legacy workshop is unavailable"
    get("/intake.js")
    get("/episodes.js")
    catalog = get("/api/v2/intake/catalog").json()
    families, motifs = catalog["families"], catalog["motifs"]
    assert len(families) == 20 and len(motifs) == 146, "catalog inventory differs from pinned profile"
    assert {item for group in families for item in group["motifs"]} == set(motifs), "motif reachability differs"
    completed.append("normal_entry_and_catalog")

    v2 = get("/api/v2/openapi.json").json()
    intake_contract = get("/api/v2/intake/openapi.json").json()
    expected = os.environ.get("LEVELUPDIAG_MK_VERSION", "2.9.0")
    intake_version = os.environ.get("LEVELUPDIAG_INTAKE_VERSION", "1.5.0")
    episode_version = os.environ.get("LEVELUPDIAG_EPISODE_VERSION", "2.5.0")
    assert v2["info"]["version"] == episode_version and intake_contract["info"]["version"] == intake_version
    assert "/api/v2/episodes/{episode_id}/orders/{order_id}/task-completed" in v2["paths"]
    assert "/api/v2/intake/episodes/{identifier}/casefile" in intake_contract["paths"]
    completed.append("v2_contract_separate_from_v1")

    draft = write(INTAKES, payload={"motifs": ["abdpain", "abdpain", "cough"]}, status=201)
    intake = f"{INTAKES}/{draft['id']}"
    workflow = f"/api/v2/episodes/{draft['id']}"
    assert [motif["id"] for motif in draft["motifs"]] == ["abdpain", "cough"]
    get(workflow, status=404)
    start = write(intake + "/simulate", draft["revision"])
    assert start["id"] == draft["id"] and start["revision"] > draft["revision"]
    state = get(workflow).json()
    for code, value in (LEGACY_ANSWERS if expected == "2.2.0" else ANSWERS):
        assert state["assessment"]["observation"] == code
        state = write(workflow + "/observations", state["revision"], {"values": {code: value}})
    assert state["assessment"]["phase"] == "investigate"
    completed.append("one_episode_adaptive_questions")

    last_order = None
    for test in ("screen", "confirm"):
        assert any(choice["available"] and choice["test"] == test for choice in state["choices"])
        key = str(uuid4())
        requested_at = state["revision"]
        state = write(workflow + "/orders", requested_at, {"test": test}, key=key)
        assert state["order"]["task_status"] == "queued"
        assert write(workflow + "/orders", requested_at, {"test": test}, key=key) == state
        last_order = workflow + "/orders/" + state["order"]["id"]
        write(last_order + "/result", state["revision"], {"value": "positive", "version": 1}, status=409)
        drain()
        state = get(workflow).json()
        assert state["order"]["task_status"] == "accepted"
        assert state["order"]["task_receipt"]["provider"] == "simulation"
        current_revision = state["revision"]
        drain()
        assert get(workflow).json()["revision"] == current_revision
        state = write(last_order + "/task-completed", state["revision"])
        assert state["order"]["task_status"] == "completed" and test not in state["results"]
        result = {"value": "positive", "version": 1}
        state = write(last_order + "/result", state["revision"], result)
        assert state["results"].get(test) == "positive"
        assert write(last_order + "/result", state["revision"], result)["revision"] == state["revision"]
    completed.append("task_receipt_and_result_distinct")
    completed.append("task_and_result_replay_idempotent")
    completed.append("result_reassessment_to_second_exam")

    signed = write(workflow + "/decision", state["revision"], {"disposition": "accept"})
    assert signed["status"] == "closed" and signed["decision"]["disposition"] == "accept"
    state = write(last_order + "/result", signed["revision"], {"value": "negative", "version": 2})
    assert state["status"] == "open" and state["decision_needs_review"]
    assert state["decision"] == signed["decision"] and state["assessment"]["review_kind"] == "excluded"
    completed.append("signed_decision_correction_and_history")

    path = intake + "/casefile"
    get(path, status=401, authenticated=False)
    response = get(path)
    projection = response.json()
    validate(projection)
    assert response.headers.get("cache-control") == "no-store"
    assert projection["format"] == "medikristal.episode-de-soins/2.0"
    assert projection["episode"]["id"] == draft["id"] and projection["episode"]["revision"] == state["revision"]
    assert projection["workflow"]["review_required"] and len(projection["workflow"]["results"]) == 2
    archived = get(path + "?revision=1").json()
    assert archived["workflow"]["status"] == "not_assessed"
    completed.append("private_versioned_dossier")
    return completed


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    if not __debug__ or not os.environ.get("MEDIKRISTAL_DATABASE_URL", "").startswith("sqlite+pysqlite:///"):
        print(json.dumps({"error": "assertions and an isolated SQLite database are required"}))
        return 1
    sys.path.insert(0, str(root / "backend"))
    try:
        import httpx  # TestClient requires this optional dependency.
        from fastapi.testclient import TestClient
        from jsonschema import Draft202012Validator, FormatChecker
        from medikristal.app import app
        from medikristal.worker import drain_once
    except ModuleNotFoundError as error:
        print(json.dumps({"missing_module": error.name}))
        return 3 if not (error.name or "").startswith("medikristal") else 1

    schema = json.loads((root / "contracts/episode-de-soins-v2.schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    with TestClient(app) as client:
        checks = exercise(client, drain_once, validator.validate)
    print(json.dumps({"checks": checks, "scope": "local synthetic TestClient / SQLite"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
