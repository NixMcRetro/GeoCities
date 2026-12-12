import unittest
from storage_comparison_trial import sha
from storage_url_resolution_trial import Resolver, Rule, lookup_key

BASE = "http://synthetic.invalid"
OTHER = "http://other.invalid"


def make_rows():
    records = [
        (BASE+"/Area/Case", b"a"),
        (BASE+"/Area/Case", b"a"),
        ("http://SYNTHETIC.invalid/Area/Case", b"b"),
        (BASE+"/Area/case", b"c"),
        (BASE+"/Unique", b"d"),
        (BASE+"/Unique", b"d"),
        (BASE+"/a%2Fb", b"e"),
        (BASE+"/a/b", b"f"),
        (BASE+"/file%3Fq", b"g"),
        (BASE+"/file?q", b"h"),
        (BASE+"/Unique?", b"i"),
        (BASE+"/%FF", b"j"),
        (BASE+"/%ff", b"k"),
    ]
    return [(dict(ordinal=i, url_identity=url, size=len(p), sha256=sha(p)),p)
            for i,(url,p) in enumerate(records)]


def rule(source, target, tier):
    return Rule(source, target, tier, "synthetic:fixture-v1")


class ResolutionTests(unittest.TestCase):
    def test_host_case_exact_and_payload_conflict(self):
        r = Resolver(make_rows())
        v = r.resolve("http://Synthetic.invalid/Area/Case")
        self.assertEqual(v.tier, "exact")
        self.assertEqual(v.ordinals, (0,1,2))
        self.assertTrue(v.ambiguous and v.payload_conflict)
        self.assertEqual(r.resolve(BASE+"/Area/case").ordinals,(3,))
        v = r.resolve(BASE+"/Unique")
        self.assertEqual(v.ordinals,(4,5))
        self.assertFalse(v.ambiguous)

    def test_explicit_alias_precedence_and_no_transitive_chain(self):
        r = Resolver(make_rows(), [
            rule(BASE+"/Unique", BASE+"/Area/case","alias"),
            rule(OTHER+"/id", BASE+"/Unique","alias"),
            rule(BASE+"/UNIQUE", BASE+"/Area/case","alias"),
            rule(BASE+"/UNIQUE", BASE+"/Unique","case"),
        ])
        self.assertEqual(r.resolve(BASE+"/Unique").ordinals,(4,5))
        self.assertEqual(r.resolve(OTHER+"/id").ordinals,(4,5))
        self.assertEqual(r.resolve(BASE+"/UNIQUE").ordinals,(3,))
        self.assertEqual(r.resolve(BASE+"/unique").tier,"missing")
        with self.assertRaises(ValueError):
            Resolver(make_rows(),[rule(OTHER+"/id2",OTHER+"/id","alias")])

    def test_ambiguous_fallback_and_duplicates(self):
        r = Resolver(make_rows(), [
            rule(BASE+"/Area/CASE",BASE+"/Area/Case","case"),
            rule(BASE+"/Area/CASE",BASE+"/Area/case","case"),
            rule(BASE+"/unique",BASE+"/Unique","case"),
        ])
        v = r.resolve(BASE+"/Area/CASE")
        self.assertEqual(v.tier,"case")
        self.assertEqual(v.ordinals,(0,1,2,3))
        self.assertEqual(len(v.candidates),2)
        self.assertTrue(v.ambiguous)
        v = r.resolve(BASE+"/unique")
        self.assertEqual(v.ordinals,(4,5))
        self.assertFalse(v.ambiguous)

    def test_literal_targets_and_rejected_rules(self):
        r = Resolver(make_rows())
        for target, ids in [("/a%2Fb",(6,)),("/a/b",(7,)),("/file%3Fq",(8,)),
                            ("/file?q",(9,)),("/Unique?",(10,)),("/%FF",(11,)),
                            ("/%ff",(12,)),("/a%2fb",())]:
            self.assertEqual(r.resolve(BASE+target).ordinals,ids)
        for bad in [BASE+"/a%", BASE+"/../x", BASE+"/x#y", BASE+"/a\\b",
                    "http://user@synthetic.invalid/","http://example.com/"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lookup_key(bad)
        for bad in [rule(BASE+"/%FF",BASE+"/%ff","case"),
                    rule(BASE+"/unique?",BASE+"/Unique","case"),
                    Rule(OTHER+"/id",BASE+"/Unique","alias","unreviewed"),
                    rule(BASE+"/Unique",BASE+"/Unique","alias")]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Resolver(make_rows(),[bad])
