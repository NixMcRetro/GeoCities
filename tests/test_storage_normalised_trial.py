import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from storage_comparison_trial import BACKENDS, canonical, sha, usage
from storage_manifest_trial import ManifestTrial, stage as original_stage
from storage_normalised_trial import encode, expand, verified_expand, compact_rows, stage, verify_stage
from storage_temporal_scaling_trial import PROFILES, fixture as scale_fixture
from test_storage_manifest_trial import fixture
from test_storage_capture_time_trial import evidence, EARLY, LATE


class NormalisedTests(unittest.TestCase):
    def test_roundtrip_preserves_claim_order_duplicates_and_unknowns(self):
        rows,responses,sources=fixture()
        rows[0]=replace(rows[0],evidence=(evidence(EARLY),evidence(EARLY),evidence(LATE)))
        sources[0]=replace(sources[0],cohorts=sources[0].cohorts*2)
        t=ManifestTrial(rows,responses,sources)
        data=encode(t)
        raw=t.manifest()
        self.assertEqual(expand(data),raw)
        self.assertEqual(verified_expand(data,t,sha(raw)),raw)
        self.assertEqual(data,encode(ManifestTrial(rows[::-1],responses[::-1],sources[::-1])))
        self.assertEqual(len(compact_rows(t)),len(rows))
        self.assertNotEqual(compact_rows(t)[1][0]["record_sha256"],compact_rows(t)[2][0]["record_sha256"])

    def test_reject_mutation_even_if_normalised_hash_recomputed(self):
        t=ManifestTrial(*fixture())
        data=encode(t)
        pin=sha(t.manifest())
        def mutated(change):
            value=json.loads(data)
            change(value)
            return canonical(value)
        mutations=[
            lambda x:x["rows"].pop(),
            lambda x:x["rows"][1].__setitem__(1,True),
            lambda x:x["rows"][1].__setitem__(1,99999),
            lambda x:x["tables"]["urls"].append("unused"),
            lambda x:x["tables"]["sources"][0].__setitem__(2,"b"*64),
            lambda x:x["rows"][1].__setitem__(10,2),
            lambda x:x["rows"][0].__setitem__(6,[]),
            lambda x:x["tables"]["responses"][0].__setitem__(0,404),
            lambda x:x["rows"].reverse()]
        for change in mutations:
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    verified_expand(mutated(change),t,pin)
        for bad in (data+b" ",data[:-1]):
            with self.assertRaises(ValueError):
                verified_expand(bad,t,pin)

    def test_stage_and_retained_corruption(self):
        t=ManifestTrial(*fixture())
        pin=sha(t.manifest())
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    stage(root,backend,t,pin)
                    self.assertTrue(verify_stage(root,backend,t,pin))
                    p=root/"normalised.json"
                    x=json.loads(p.read_bytes())
                    x["tables"]["responses"][0][0]=404
                    p.write_bytes(canonical(x))
                    with self.assertRaises(ValueError):
                        verify_stage(root,backend,t,pin)
                    with self.assertRaises(ValueError):
                        stage(root,backend,t,pin)
                    stage(root.with_name(backend+"-fresh"),backend,t,pin)
                    self.assertTrue(p.exists())

    def test_compare_same_profiles_all_backends(self):
        with tempfile.TemporaryDirectory() as tmp:
            for profile in PROFILES:
                t=scale_fixture(profile)
                pin=sha(t.manifest())
                result={}
                for backend in BACKENDS:
                    with self.subTest(profile=profile,backend=backend):
                        a=Path(tmp)/(profile+"-"+backend+"-old")
                        b=Path(tmp)/(profile+"-"+backend+"-new")
                        original_stage(a,backend,t,pin)
                        stage(b,backend,t,pin)
                        self.assertEqual(verified_expand((b/"normalised.json").read_bytes(),t,pin),t.manifest())
                        result[backend]=dict(original=usage(a),normalised=usage(b))
                print("GEOCITIES_NORMALISED "+json.dumps(dict(profile=profile,
                    original_manifest_bytes=len(t.manifest()),normalised_manifest_bytes=len(encode(t)),
                    pin=pin,backends=result),sort_keys=True),flush=True)
