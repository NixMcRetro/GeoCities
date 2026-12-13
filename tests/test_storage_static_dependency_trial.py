import unittest
from dataclasses import replace
from storage_comparison_trial import sha
from storage_manifest_trial import ManifestTrial, Provenance
from storage_resource_time_trial import Response
from storage_static_dependency_trial import scan, resolve, MAX_BYTES, MAX_REFS
from test_storage_capture_time_trial import row, evidence, EARLY, URL
from test_storage_manifest_trial import claim


def fixture(data, url=URL):
    r=row(0,data,evidence(EARLY),url=url)
    return ManifestTrial([r],[Response(0,200)],
        [Provenance(0,"synthetic:c","synthetic:a","a"*64,0,"member:0",(claim("A"),))])


def parse(data,kind="html",url=URL):
    t=fixture(data,url)
    return scan(t,sha(t.manifest()),0,kind)


class StaticDependencyTests(unittest.TestCase):
    def test_legacy_refs_and_original_byte_spans(self):
        data=(b'<HTML><BODY BACKGROUND="BG.GIF"><IMG SRC="A%2Fb.gif?Q=1&amp;X=2">'
              b'<FRAME SRC="frame.htm"><IFRAME SRC="f.htm"></IFRAME><BGSOUND SRC="song.MID">'
              b'<EMBED SRC="song.mid"><OBJECT DATA="x.swf"><PARAM NAME="movie" VALUE="x.swf">'
              b'<A HREF="index.htm#here">link</A><LINK REL="stylesheet" HREF="Style.css">')
        r=parse(data)
        refs=[e.reference for e in r.edges]
        self.assertEqual([e.role for e in refs],["background","image","frame","frame",
            "media","media","object","object-param","navigation","link"])
        for ref in refs:
            self.assertEqual(bytes.fromhex(ref.raw_hex),data[ref.start:ref.end])
        self.assertEqual(r.edges[1].literal_url,URL+"A%2Fb.gif?Q=1&X=2")
        self.assertEqual(r.edges[8].fragment,"here")
        self.assertEqual(r.edges[7].state,"unsupported-role")
        self.assertFalse(r.complete)

    def test_base_relative_and_exact_identity(self):
        data=b'<img src="A%2fB?"><base href="../Else/"><img src="A%2FB?"><a href="#x">'
        r=parse(data)
        base="http://synthetic.invalid/Area/Else/"
        self.assertEqual(r.edges[0].literal_url,base+"A%2fB?")
        self.assertEqual(r.edges[2].literal_url,base+"A%2FB?")
        self.assertEqual(r.edges[3].state,"fragment-only")
        self.assertTrue(r.complete)
        self.assertEqual(resolve(URL,"x//y")[0],URL+"x//y")
        self.assertEqual(resolve(URL,"../case")[0],"http://synthetic.invalid/Area/case")
        self.assertEqual(resolve(URL,"?")[0],URL+"?")
        self.assertEqual(resolve(URL,"a%FF")[0],URL+"a%FF")

    def test_stylesheets_and_inline_css(self):
        css=b'/* url(fake.gif) */ @import "a.css"; @import url(b.css); .x {background: URL( "PIC.GIF" ); content:"url(no.gif)"}'
        r=parse(css,"css")
        self.assertEqual([e.reference.role for e in r.edges],["stylesheet","stylesheet","css-url"])
        self.assertEqual([e.literal_url for e in r.edges],[URL+"a.css",URL+"b.css",URL+"PIC.GIF"])
        self.assertTrue(r.complete)
        html=b'<style>\n.x {background:url(a.gif)}</style><div style="background:url(b.gif)">'
        r=parse(html)
        self.assertEqual([e.literal_url for e in r.edges],[URL+"a.gif",URL+"b.gif"])
        for e in r.edges:
            ref=e.reference
            self.assertEqual(bytes.fromhex(ref.raw_hex),html[ref.start:ref.end])

    def test_unsupported_dynamic_and_encoding_never_executed(self):
        data=(b'<script>document.write("<img src=secret>")</script>'
              b'<img src="\xff.gif" onload="alert(1)" srcset="a 1x,b 2x">'
              b'<script src="x.js"></script><img src="https://example.org/a">'
              b'<style>.x{background:url("a\\62.gif")}</style>')
        r=parse(data)
        self.assertEqual(len(r.edges),4)
        self.assertEqual([e.state for e in r.edges],["unsupported-reference-bytes",
            "unsupported-role","external-dependency","unresolved"])
        self.assertEqual(bytes.fromhex(r.edges[0].reference.raw_hex),b"\xff.gif")
        self.assertFalse(r.complete)
        self.assertTrue(any(reason=="unsupported-css-escape" for _,reason in r.issues))

    def test_caps_wrong_pin_and_ambiguous_base(self):
        t=fixture(b'<img src="a">')
        with self.assertRaises(ValueError):
            scan(t,"0"*64,0,"html")
        for data in (b"x"*(MAX_BYTES+1),b'<img src="a">'*(MAX_REFS+1)):
            with self.assertRaises(ValueError):
                parse(data)
        r=parse(b'<base href="/a/"><base href="/b/"><img src="x">')
        self.assertFalse(r.complete)
        self.assertEqual(r.edges[-1].state,"unresolved")
        r=parse(b'<img src="a" src="b">')
        self.assertFalse(r.complete)
        self.assertEqual(r.edges[-1].state,"unsupported-role")

    def test_deterministic_pinned_report(self):
        data=b'<img src="Case.gif"><img src="case.gif"><img src="Case.gif">'
        r=parse(data)
        self.assertEqual(r,parse(data))
        self.assertEqual(r.payload_sha256,sha(data))
        self.assertEqual(r.ordinal,0)
        self.assertEqual(r.document_url,URL)
        self.assertEqual([e.literal_url for e in r.edges],
            [URL+"Case.gif",URL+"case.gif",URL+"Case.gif"])
        self.assertNotEqual(r.edges[0].reference.start,r.edges[2].reference.start)

    def test_iframe_fallback_is_not_normal_page_markup(self):
        r=parse(b'<iframe src="frame.htm"><img src="fallback.gif"></iframe><img src="outside.gif">')
        self.assertEqual([e.literal_url for e in r.edges],[URL+"frame.htm",URL+"outside.gif"])
        self.assertFalse(r.complete)
        self.assertTrue(any(reason=="unparsed-iframe-fallback" for _,reason in r.issues))
        r=parse(b'<iframe src="frame.htm"><img src="not-normal-markup.gif">')
        self.assertEqual([e.literal_url for e in r.edges],[URL+"frame.htm"])
        self.assertIn("unclosed-iframe",[reason for _,reason in r.issues])
        self.assertFalse(r.complete)
