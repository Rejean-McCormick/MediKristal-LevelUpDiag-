import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from levels.mk45_corpus_bridges import FILES, FORMAT, audit, checked_path

def write(root, rel, value):
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value), encoding="utf-8")
    return hashlib.sha256(target.read_bytes()).hexdigest()

def fixture(root):
    index = "a"*64; projection = "b"*64
    ns = "urn:test:cim-11"
    ws = "workspaces/cim-11-attempt-001"
    base = {"format": FORMAT, "clinical_admission": False, "publication": "not_authorized",
            "index_sha256": index, "projection_sha256": projection, "dispositions": {"fixture": 2}}
    entry = {"source": "cim-11", "namespace_id": ns, "source_records": 2, "assertions": 3, "entities": 4}
    sets = {"clinical_admission": False, "redistribution": "not_authorized", "index_sha256": index,
            "projection_sha256": projection, "sets": [{"records": 2, "occurrences": 3}]}
    files = {}
    for name in FILES:
        data = sets if name == "source-record-sets.json" else {}
        files[name] = write(root,"prepared/cim-11/"+name,data)
        assert files[name] == write(root,ws+"/canon/domain/medikristal/"+name,data)
    q = {"valid": True, "reference_coverage_match": True, "read_only": True, "framework_version": "11.0.0-draft.4",
         "namespace_id": ns, "graph_sha256": files["semantic-graph.json"], "catalog_sha256": files["dictionary-catalog.json"],
         "integration_pack": "coverage-and-check-matched"}
    r = {"source":"cim-11","status":"native_build_verified","clinical_admission":False,"publication":"not_published","activation":"not_activated",
         "members":6,"files":files,"workspace":ws,"commitment":"sha256:"+"c"*64,"state_ref":"urn:test:state"}
    r["qualification_sha256"]=write(root,ws+"/derived/medikristal/qualification.json",q)
    r["build_receipt_sha256"]=write(root,ws+"/build/v9/build-receipt.json",{})
    r["snapshot_sha256"]=write(root,ws+"/build/v9/state-snapshot.json",{"state_ref":r["state_ref"],"logical_commitment":{"digest":r["commitment"]},"members":[{"artifact_id":ns+":"+n} for n in FILES]})
    write(root,"receipts/cim-11.json",r)
    write(root,"prepared/preparation.json",dict(base,records=2,occurrences=3,bridges=[dict(entry,files=files)]))
    status=dict(base,phase="native_builds_complete",scanned_rows=2,verified_occurrences=3,
                identity_lookup_sha256=write(root,"identity-lookup.sqlite",{}),bridges=[dict(entry,**{k:v for k,v in r.items() if k!="source"})])
    write(root,"status.json",status)
    return {"expected_bridge_index_sha256":index,"expected_bridge_counts":{"cim-11":[2,3,4]}}

class CorpusBridgeTests(unittest.TestCase):
    def test_missing_or_active_cannot_pass(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            self.assertEqual(audit(root,{})[0],"BLOCKED")
            expected=fixture(root)
            status=json.loads((root/"status.json").read_text())
            status["phase"]="authoring";status["bridges"][0]["status"]="native_build_in_progress"
            write(root,"status.json",status)
            self.assertEqual(audit(root,expected)[0],"BLOCKED")
    def test_completed_receipts_and_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);expected=fixture(root)
            self.assertEqual(audit(root,expected)[0],"PASS")
            write(root,"workspaces/cim-11-attempt-001/canon/domain/medikristal/semantic-graph.json",{"changed":True})
            self.assertEqual(audit(root,expected)[0],"FAIL")
    def test_unqualified_and_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);expected=fixture(root)
            r=json.loads((root/"receipts/cim-11.json").read_text());r["clinical_admission"]=True
            write(root,"receipts/cim-11.json",r)
            self.assertEqual(audit(root,expected)[0],"FAIL")
            with self.assertRaises(ValueError): checked_path(root,"../outside.json")
