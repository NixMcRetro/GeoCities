import unittest
import struct
import zlib
from dataclasses import replace
from storage_comparison_trial import sha,canonical
from storage_manifest_trial import ManifestTrial, Provenance
from storage_resource_time_trial import Response
from storage_payload_assessment_trial import assess, MAX_BYTES
from storage_candidate_registry_trial import Registry, Collection, Coverage, Mapping
from test_storage_capture_time_trial import row, evidence, EARLY, LATE, URL
from test_storage_manifest_trial import claim

GIF=bytes.fromhex("47494638396101000100800000000000ffffff2c00000000010001000002024401003b")
MIDI=bytes.fromhex("4d546864000000060000000100604d54726b0000000400ff2f00")
ERROR=b"<html><title>404 Page Not Found</title><body>missing</body></html>"
TARGET=URL+"Picture.GIF"
MIRROR="http://mirror.invalid/copy.gif"

def chunk(t,b):
    return struct.pack(">I",len(b))+t+b+struct.pack(">I",zlib.crc32(t+b))

PNG=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,0,0,0,0))+chunk(b"IDAT",zlib.compress(b"\x00\x00"))+chunk(b"IEND",b"")

def fixture(payloads,statuses=None,urls=None,collections=None):
    rows=[row(i,p,evidence(LATE if i==2 else EARLY),
              url=(urls or [TARGET]*len(payloads))[i]) for i,p in enumerate(payloads)]
    sources=[Provenance(i,(collections or ["synthetic:original"]*len(rows))[i],
               "synthetic:archive","a"*64,i,"member:"+str(i),(claim("A"),)) for i in range(len(rows))]
    return ManifestTrial(rows,[Response(i,s) for i,s in enumerate(statuses or [200]*len(rows))],sources)

def check(data,kind,status=200,**kw):
    t=fixture([data],[status])
    return assess(t,sha(t.manifest()),0,kind,**kw)

class PayloadAssessmentTests(unittest.TestCase):
    def test_structural_subset_and_truncation(self):
        for data,kind in ((GIF,"gif"),(PNG,"png"),(MIDI,"midi")):
            with self.subTest(kind=kind):
                a=check(data,kind)
                self.assertEqual((a.observed_kind,a.structure),(kind,"framing-pass"))
                self.assertFalse(a.reasons)
                self.assertEqual(a.payload_sha256,sha(data))
                self.assertEqual(check(data[:-1],kind).structure,"invalid-framing")
                self.assertEqual(check(data+b"x",kind).structure,"invalid-framing")
        damaged=PNG[:-5]+bytes([PNG[-5]^1])+PNG[-4:]
        self.assertEqual(check(damaged,"png").structure,"invalid-framing")

    def test_http_error_soft_404_and_mismatch_are_independent(self):
        a=check(ERROR,"image")
        self.assertEqual(a.response_state,"captured-success")
        self.assertTrue(a.soft_404_suspected)
        self.assertIn("format-mismatch",a.reasons)
        a=check(GIF,"image",404)
        self.assertEqual(a.structure,"framing-pass")
        self.assertEqual(a.response_state,"captured-http-error")
        self.assertEqual(check(GIF,"image",None).response_state,"unknown-status")
        self.assertFalse(check(b"<html><title>My 404th birthday</title></html>","html").soft_404_suspected)

    def test_no_full_decode_or_implicit_validity(self):
        fake=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1,1,8,0,0,0,0))+chunk(b"IDAT",b"not a deflate stream")+chunk(b"IEND",b"")
        self.assertEqual(check(fake,"png").structure,"framing-pass")
        self.assertEqual(check(b"\xff\xd8\xff","image").structure,"unverified-format")
        self.assertEqual(check(b"","gif").structure,"empty-payload")
        self.assertEqual(check(b"x"*(MAX_BYTES+1),"unknown").structure,"unassessed-size-cap")
        a=check(GIF,"image",quarantine_evidence="synthetic:quarantine:1")
        self.assertIn("quarantined",a.reasons)
        t=fixture([GIF])
        with self.assertRaises(ValueError):
            assess(t,"0"*64,0,"image")

COLS=[Collection("synthetic:original","original","synthetic:role:1"),
      Collection("synthetic:rebuild","historical-comparison","synthetic:role:2"),
      Collection("synthetic:mirror","external-mirror","synthetic:role:3"),
      Collection("synthetic:other","original","synthetic:role:4"),
      Collection("synthetic:archive","archived-recovery","synthetic:role:5"),
      Collection("synthetic:unknown","original","synthetic:role:6")]
COV=[Coverage("synthetic:other",TARGET,"indexed-scope","synthetic:coverage:1"),
     Coverage("synthetic:archive",TARGET,"partial","synthetic:coverage:2")]
MAP=[Mapping(3,TARGET,"synthetic:mapping:1")]

def registry():
    t=fixture([ERROR,GIF,GIF,GIF,GIF],urls=[TARGET,TARGET,TARGET,MIRROR,TARGET.lower().replace("area","Area")],
              collections=["synthetic:original","synthetic:rebuild","synthetic:original","synthetic:mirror","synthetic:mirror"])
    return t,Registry(t,sha(t.manifest()),COLS,COV,MAP)

class CandidateRegistryTests(unittest.TestCase):
    def test_retains_conflicts_and_roles_without_winner(self):
        t,r=registry(); pin=sha(r.manifest())
        q=r.discover(pin,TARGET,"image")
        self.assertIsNone(q["selected"])
        self.assertEqual([c["ordinal"] for c in q["candidates"]],[0,1,2,3])
        self.assertEqual(q["discovery_order"],[0,2,1,3])
        self.assertTrue(q["candidates"][0]["assessment"]["soft_404_suspected"])
        self.assertEqual(q["candidates"][1]["payload_sha256"],q["candidates"][2]["payload_sha256"])
        self.assertEqual(q["candidates"][3]["source_url"],MIRROR)
        self.assertEqual(q["candidates"][3]["match"],"explicit-mapping")
        self.assertEqual(q["candidates"][2]["capture_bounds"][0],LATE)
        bycol={c["collection"]:c for c in q["coverage"]}
        self.assertEqual(bycol["synthetic:other"]["absence"],"no-known-capture")
        self.assertEqual(bycol["synthetic:archive"]["absence"],"not-yet-indexed")
        self.assertEqual(bycol["synthetic:unknown"]["absence"],"coverage-unknown")
        self.assertEqual(r.discover(pin,TARGET,"image",quarantine={1:"synthetic:quarantine:x"})["candidates"][1]["assessment"]["quarantine_evidence"],"synthetic:quarantine:x")

    def test_canonical_pin_and_changed_candidate_universe(self):
        t,r=registry(); data=r.manifest(); pin=sha(data)
        reordered=Registry(t,sha(t.manifest()),COLS[::-1],COV[::-1],MAP[::-1])
        self.assertEqual(reordered.manifest(),data)
        self.assertEqual(canonical(reordered.discover(pin,TARGET,"image")),
                         canonical(r.discover(pin,TARGET,"image")))
        changed=Registry(t,sha(t.manifest()),COLS,[replace(COV[0],state="partial"),COV[1]],MAP)
        with self.assertRaises(ValueError):
            changed.verify(changed.manifest(),pin)
        with self.assertRaises(ValueError):
            r.verify(data+b" ",sha(data+b" "))
        changed=Registry(t,sha(t.manifest()),COLS,COV,[])
        with self.assertRaises(ValueError):
            changed.discover(pin,TARGET,"image")

    def test_rejects_bad_roles_mapping_and_coverage(self):
        t,r=registry(); p=sha(t.manifest())
        for cols,cov,maps in ((COLS[1:],COV,MAP),(COLS+C0(),COV,MAP),
                              (COLS,COV+COV,MAP),(COLS,COV,[Mapping(0,URL+"alias","synthetic:mapping:x")]),
                              (COLS,COV,[Mapping(99,TARGET,"synthetic:mapping:x")])):
            with self.subTest(cols=cols,cov=cov,maps=maps),self.assertRaises(ValueError):
                Registry(t,p,cols,cov,maps)
        with self.assertRaises(ValueError):
            r.discover(sha(r.manifest()),TARGET,"image",quarantine={4:"synthetic:quarantine:x"})

def C0():
    return [replace(COLS[0],role="external-mirror")]
