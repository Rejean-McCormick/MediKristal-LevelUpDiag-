"""Read-only evidence reconciliation for the MediKristal 2.9 corpus bridge.

This verifies local artifacts against recorded receipts; it is not a fresh
authoring/qualification run, clinical validation, or a signature attestation.
"""
from __future__ import annotations

import re
from pathlib import Path
from ._mk_common import mkcfg, read_json, sha256, target

FILES = {
    "identity-registry.json", "semantic-graph.json", "dictionary-catalog.json",
    "external-crosswalk.json", "source-identities.json", "source-record-sets.json",
}
HEX = re.compile(r"^[a-f0-9]{64}$")
FORMAT = "medikristal.corpus-bridge/1"


def checked_path(root: Path, rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or not (root / p).resolve().is_relative_to(root.resolve()):
        raise ValueError("Unsafe evidence path")
    candidate = root / p
    if any((root / Path(*p.parts[:i])).is_symlink() for i in range(1, len(p.parts)+1)):
        raise ValueError("Symlink evidence path")
    if not candidate.is_file():
        raise FileNotFoundError("Evidence file missing")
    return candidate


def digest_matches(root, rel, expected):
    return isinstance(expected, str) and HEX.fullmatch(expected) and sha256(checked_path(root, rel)) == expected


def distinct_sources(rows):
    out = {}
    for row in rows:
        source = row["source"]
        if source in out:
            raise ValueError("Duplicate bridge source")
        out[source] = row
    return out


def audit(root: Path, expected: dict):
    if not root.is_dir() or not (root / "status.json").is_file():
        return "BLOCKED", {"reason": "Local bridge campaign evidence not present"}
    try:
        stat = read_json(checked_path(root, "status.json"))
        if stat["format"] != FORMAT or stat["clinical_admission"] is not False or stat["publication"] != "not_authorized":
            raise ValueError("Wrong bridge status or unauthorized use")
        if stat["index_sha256"] != expected["expected_bridge_index_sha256"]:
            raise ValueError("Unexpected source index")
        if stat["phase"] in {"inventory_complete", "scanning", "preparing", "prepared"}:
            return "BLOCKED", {"reason": "Native authoring not complete", "phase": stat["phase"]}
        plan = read_json(checked_path(root, "prepared/preparation.json"))
        if (plan["format"] != FORMAT or plan["clinical_admission"] is not False or
                plan["publication"] != "not_authorized" or
                plan["index_sha256"] != stat["index_sha256"] or
                plan["projection_sha256"] != stat["projection_sha256"] or
                plan["records"] != stat["scanned_rows"] or
                plan["occurrences"] != stat["verified_occurrences"] or
                plan["dispositions"] != stat["dispositions"] or
                sum(plan["dispositions"].values()) != plan["records"]):
            raise ValueError("Plan and status disagree")
        rows, plans = distinct_sources(stat["bridges"]), distinct_sources(plan["bridges"])
        counts = expected["expected_bridge_counts"]
        if set(rows) != set(plans) or set(rows) != set(counts):
            raise ValueError("Source coverage mismatch")
        if (sum(c[0] for c in counts.values()) != plan["records"] or
                sum(c[1] for c in counts.values()) != plan["occurrences"]):
            raise ValueError("Pinned coverage totals differ")
        if not digest_matches(root, "identity-lookup.sqlite", stat["identity_lookup_sha256"]):
            raise ValueError("Derived identity lookup hash mismatch")
        results = []
        for source, row in sorted(rows.items()):
            p = plans[source]
            if [row[k] for k in ("source_records", "assertions", "entities")] != counts[source]:
                raise ValueError("Source counts differ: " + source)
            if any(row[k] != p[k] for k in ("namespace_id", "source_records", "assertions", "entities")):
                raise ValueError("Plan counts differ: " + source)
            if row["status"] != "native_build_verified":
                results.append({"source": source, "status": row["status"], "verified": False})
                continue
            r = read_json(checked_path(root, "receipts/" + source + ".json"))
            if (r["source"] != source or r["status"] != "native_build_verified" or
                    r["clinical_admission"] is not False or r["publication"] != "not_published" or
                    r["activation"] != "not_activated" or r["members"] != 6 or
                    r["files"] != p["files"] or set(r["files"]) != FILES or
                    any(row[k] != r[k] for k in ("commitment", "members", "snapshot_sha256", "qualification_sha256", "build_receipt_sha256"))):
                raise ValueError("Native receipt conflicts: " + source)
            ws = r["workspace"]
            if not re.fullmatch(r"workspaces/" + re.escape(source) + r"-attempt-[0-9]{3,}", ws):
                raise ValueError("Unrecognized workspace path")
            for name, digest in r["files"].items():
                if not digest_matches(root, "prepared/" + source + "/" + name, digest):
                    raise ValueError("Prepared artifact hash mismatch: " + source)
                if not digest_matches(root, ws + "/canon/domain/medikristal/" + name, digest):
                    raise ValueError("Canon artifact hash mismatch: " + source)
            for rel, key in (("build/v9/state-snapshot.json", "snapshot_sha256"),
                             ("build/v9/build-receipt.json", "build_receipt_sha256"),
                             ("derived/medikristal/qualification.json", "qualification_sha256")):
                if not digest_matches(root, ws + "/" + rel, r[key]):
                    raise ValueError("Native proof hash mismatch: " + source)
            q = read_json(checked_path(root, ws + "/derived/medikristal/qualification.json"))
            state = read_json(checked_path(root, ws + "/build/v9/state-snapshot.json"))
            sets = read_json(checked_path(root, ws + "/canon/domain/medikristal/source-record-sets.json"))
            if (q["valid"] is not True or q["reference_coverage_match"] is not True or
                    q["read_only"] is not True or q["framework_version"] != "11.0.0-draft.4" or
                    q["namespace_id"] != p["namespace_id"] or
                    q["graph_sha256"] != r["files"]["semantic-graph.json"] or
                    q["catalog_sha256"] != r["files"]["dictionary-catalog.json"] or
                    q["integration_pack"] != "coverage-and-check-matched" or
                    state["state_ref"] != r["state_ref"] or
                    state["logical_commitment"]["digest"] != r["commitment"] or
                    {member["artifact_id"] for member in state["members"]} !=
                    {p["namespace_id"] + ":" + name for name in FILES} or
                    len(state["members"]) != r["members"] or
                    sets["clinical_admission"] is not False or sets["redistribution"] != "not_authorized" or
                    sets["index_sha256"] != plan["index_sha256"] or sets["projection_sha256"] != plan["projection_sha256"] or
                    sum(s["records"] for s in sets["sets"]) != row["source_records"] or
                    sum(s["occurrences"] for s in sets["sets"]) != row["assertions"]):
                raise ValueError("Native evidence inconsistent: " + source)
            results.append({"source": source, "status": row["status"], "verified": True,
                            "commitment": r["commitment"], "snapshot_sha256": r["snapshot_sha256"],
                            "records": row["source_records"], "assertions": row["assertions"]})
        # A campaign can advance while we hash large artifacts. Re-run rather
        # than certify a mixed-time status.
        if read_json(checked_path(root, "status.json")) != stat:
            return "BLOCKED", {"reason": "Campaign status changed; rerun"}
        count = sum(r["verified"] for r in results)
        evidence = {"phase": stat["phase"], "verified": count, "expected": len(counts),
                    "bridges": results, "scope": "local digest and receipt reconciliation only",
                    "clinical_admission": False}
        if count == len(counts) and stat["phase"] == "native_builds_complete":
            return "PASS", evidence
        if stat["phase"] in {"partial_failure", "failed"} or stat["phase"] == "native_builds_complete":
            return "FAIL", evidence
        return "BLOCKED", evidence
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return "FAIL", {"reason": type(exc).__name__, "detail": str(exc)[:300]}


def run(cfg, report):
    expected = mkcfg(cfg)
    if not expected.get("expected_bridge_counts"):
        report.add("medikristal.corpus.receipts", "SKIP", "evidence", "No corpus bridge profile configured.")
        return
    relative = Path(expected.get("corpus_bridge_root", ".local/corpus-bridges"))
    base = target(cfg).resolve()
    root = (base / relative).resolve()
    if relative.is_absolute() or not root.is_relative_to(base):
        report.add("medikristal.corpus.receipts", "CONFIG_ERROR", "evidence", "Bridge directory must be under target.")
        return
    verdict, evidence = audit(root, expected)
    report.add("medikristal.corpus.receipts", verdict, "evidence",
               "Local native bridge receipt reconciliation; not clinical qualification.", evidence=evidence)
