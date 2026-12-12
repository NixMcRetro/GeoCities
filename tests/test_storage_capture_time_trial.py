from dataclasses import replace
import unittest

from storage_comparison_trial import sha
from storage_capture_time_trial import Evidence, Observation, CaptureIndex, instant

URL = "http://synthetic.invalid/Area/1234/"
EARLY = "2001-06-01T12:00:00Z"
MID = "2004-03-02T00:00:00Z"
LATE = "2009-10-26T10:00:00Z"


def evidence(raw, meaning="capture", precision="second", locator="record:1"):
    return Evidence(meaning, raw, "synthetic:timeline-v1", locator, precision)


def row(i, payload, *claims, url=URL):
    return Observation(i, url, "696e6465782e68746d6c", 946684800000000000,
                       payload, sha(payload), tuple(claims))


def fixture():
    return [
        row(8, b"closure", evidence(LATE)),
        row(1, b"home", evidence(EARLY)),
        row(3, b"home", evidence(MID)),
        row(7, b"alternate closure", evidence(LATE)),
        row(2, b"home", evidence(EARLY, locator="record:2")),
        row(6, b"undated", evidence(LATE, "member-mtime")),
        row(5, b"year only", evidence("2004", precision="year-utc")),
        row(4, b"disputed", evidence(EARLY), evidence(LATE)),
        row(9, b"other URL", evidence(LATE), url=URL+"image.gif"),
        row(10, b"opaque", evidence("unknown zone", precision="opaque")),
    ]


class CaptureTimeTests(unittest.TestCase):
    def test_timeline_order_not_ingest_order_and_repeated_bytes(self):
        index = CaptureIndex(fixture())
        t = index.timeline(URL)
        self.assertEqual([g.at for g in t.exact], list(map(instant, (EARLY,MID,LATE))))
        self.assertEqual([g.ordinals for g in t.exact], [(1,2),(3,),(7,8)])
        self.assertEqual([g.payload_conflict for g in t.exact], [False,False,True])
        self.assertEqual(index.rows[1].digest,index.rows[3].digest)
        self.assertEqual(index.rows[1].member_mtime_ns,index.rows[8].member_mtime_ns)
        self.assertEqual(index.timeline(URL.replace("synthetic","SYNTHETIC")),t)
        self.assertEqual(index.timeline(URL+"image.gif").exact[0].ordinals,(9,))

    def test_unknown_disputed_and_year_interval(self):
        t = CaptureIndex(fixture()).timeline(URL)
        self.assertEqual(t.unknown,(6,10))
        self.assertEqual(t.disputed,(4,))
        self.assertEqual(t.intervals,((instant("2004-01-01T00:00:00Z"),
                                       instant("2005-01-01T00:00:00Z"),5),))
        # Non-capture dates must never establish capture chronology.
        for meaning in ("http-last-modified","member-mtime","packaging","ingest"):
            self.assertEqual(row(0,b"x",evidence(LATE,meaning)).chronology(),("unknown",None))
        self.assertEqual(row(0,b"x",evidence(EARLY),evidence(EARLY,locator="other")).chronology()[0],"instant")
        self.assertEqual(row(0,b"x",evidence(MID),evidence("2004",precision="year-utc")).chronology()[0],"disputed")

    def test_as_of_no_future_and_all_ties(self):
        index = CaptureIndex(fixture())
        self.assertIsNone(index.as_of(URL,"2000-01-01T00:00:00Z").selected)
        self.assertEqual(index.as_of(URL,EARLY).selected.ordinals,(1,2))
        before = index.as_of(URL,"2008-01-01T00:00:00Z")
        self.assertEqual(before.selected.ordinals,(3,))
        self.assertEqual(before.excluded_unknown,(6,10))
        self.assertEqual(before.excluded_disputed,(4,))
        self.assertEqual(len(before.excluded_intervals),1)
        self.assertEqual(index.as_of(URL,LATE).selected.ordinals,(7,8))
        self.assertTrue(index.as_of(URL,LATE).selected.payload_conflict)
        self.assertIsNone(index.as_of(URL+"missing",LATE).selected)

    def test_range_overlap_and_exclusive_end(self):
        index = CaptureIndex(fixture())
        t = index.range(URL,"2004-01-01T00:00:00Z",MID)
        self.assertEqual(t.exact,())
        self.assertEqual(len(t.intervals),1)
        t = index.range(URL,"2005-01-01T00:00:00Z",LATE)
        self.assertEqual(t.exact,())
        self.assertEqual(t.intervals,())
        self.assertEqual(t.disputed,(4,))
        with self.assertRaises(ValueError):
            index.range(URL,MID,MID)

    def test_invalid_inputs_and_fixity(self):
        good = row(0,b"x",evidence(EARLY))
        for bad in ("2001", "2001-02-30T00:00:00Z", "2001-01-01T00:00:00+00:00"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                CaptureIndex([row(0,b"x",evidence(bad))])
        for rows in ([good,good], [replace(good,payload=b"y")],
                     [replace(good,raw_name_hex="zz")],
                     [replace(good,evidence=(evidence(EARLY),)*9)],
                     [row(0,b"x",Evidence("capture",EARLY,"unreviewed","record","second"))]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                CaptureIndex(rows)
