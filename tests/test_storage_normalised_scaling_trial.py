"""Matched full and normalised-cohort published layouts, synthetic only."""
import json
from pathlib import Path
import random
import tempfile
import time
import unittest
from storage_comparison_trial import BACKENDS, sha
from storage_cohort_index_trial import verified_open
from storage_normalised_trial import compact_rows
from storage_scaling_trial import COUNT, retrieve
from storage_temporal_publication_trial import publish, inspect
from storage_temporal_scaling_trial import PROFILES, fixture, unique_usage

FORMAT="normalised-cohort-v1"


class NormalisedScalingTests(unittest.TestCase):
    def test_matched_published_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            for profile in PROFILES:
                trial=fixture(profile)
                pin=sha(trial.manifest())
                rows=compact_rows(trial)
                order=list(range(COUNT))*2
                random.Random(4605).shuffle(order)
                result={}
                for backend in BACKENDS:
                    with self.subTest(profile=profile,backend=backend):
                        full=Path(tmp)/(profile+"-"+backend+"-full")
                        compact=Path(tmp)/(profile+"-"+backend+"-compact")
                        full.mkdir()
                        compact.mkdir()
                        start=time.monotonic_ns()
                        self.assertTrue(publish(full,backend,"stage-a",trial,pin))
                        full_publish=time.monotonic_ns()-start
                        start=time.monotonic_ns()
                        self.assertTrue(publish(compact,backend,"stage-a",trial,pin,format=FORMAT))
                        compact_publish=time.monotonic_ns()-start
                        self.assertEqual(inspect(full,backend,trial,pin)["manifest_sha256"],pin)
                        self.assertEqual(inspect(compact,backend,trial,pin,format=FORMAT)["manifest_sha256"],pin)
                        stage=compact/"stage-a"
                        timings=[]
                        with verified_open(stage/"temporal",trial,pin) as reader:
                            for i in order:
                                row=trial.index.rows[i]
                                expected=trial.cohort_candidates(i,row.url)
                                start=time.monotonic_ns()
                                actual=reader.cohort(i,row.url)
                                timings.append(time.monotonic_ns()-start)
                                self.assertEqual(actual.ordinals,expected)
                                self.assertEqual(reader.as_of(row.url,row.evidence[0].raw),
                                                 trial.index.as_of(row.url,row.evidence[0].raw))
                        timings.sort()
                        lookup=retrieve(stage/"payload",backend,rows,order)
                        self.assertTrue(lookup["all_verified"])
                        result[backend]=dict(full=unique_usage(full),compact=unique_usage(compact),
                            full_publish_ns=full_publish,compact_publish_ns=compact_publish,
                            cohort_requests=len(timings),cohort_median_ns=timings[len(timings)//2],
                            cohort_p95_ns=timings[(95*len(timings)+99)//100-1],
                            ordinal_queries=lookup,
                            compact_index_allocated=(stage/"temporal"/"captures.sqlite").stat().st_blocks*512,
                            compact_manifest_bytes=(stage/"normalised.json").stat().st_size)
                print("GEOCITIES_NORMALISED_PUBLICATION "+json.dumps(
                    dict(profile=profile,pin=pin,backends=result),sort_keys=True),flush=True)
