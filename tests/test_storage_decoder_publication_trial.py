import json
import errno
from unittest.mock import patch
import os
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
import sqlite3
import test_sevenzip_decoder_trial as decoder
from storage_comparison_trial import BACKENDS,canonical,sha
from storage_cohort_index_trial import verified_open
from storage_decoder_publication_trial import prepare,commit,inspect,candidate,expected_trial
from sevenzip_job_budget import JobBudget
from sevenzip_budget_record import validate as validate_budget


class DecoderPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()

    def launch(self,mode):
        if mode.startswith("external-") and not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ")=="1":
                self.fail("Required independent generator absent")
            self.skipTest("Optional pinned 7zz oracle unavailable")
        worker=decoder.DecoderTrial()
        outcome=worker.launch_worker(mode,timeout=15)
        worker.accept_result(mode,*outcome)
        return worker.prepared_pins,outcome,worker.job_budget

    def test_actual_decoder_output_all_four_backends(self):
        for mode in ("solid","disk-multipart","external-encoded"):
            pins,outcome,budget=self.launch(mode)
            with tempfile.TemporaryDirectory() as tmp:
                for backend in BACKENDS:
                    with self.subTest(mode=mode,backend=backend):
                        root=Path(tmp)/backend; root.mkdir()
                        pin=prepare(root,backend,"attempt-a",mode,pins,outcome,budget)
                        self.assertTrue(commit(root,backend,"attempt-a",mode,pins))
                        record=inspect(root,backend,mode,pins)
                        entries,t=expected_trial(mode,pins)
                        self.assertEqual(pin,sha(t.manifest()))
                        self.assertEqual(record["storage"]["occurrences"],len(entries))
                        self.assertEqual(record["ipc_sha256"],sha(outcome[1]))
                        with verified_open(root/"attempt-a"/"stage-a"/"temporal",t,pin) as reader:
                            self.assertIsNotNone(reader)
                        if mode=="disk-multipart":
                            receipt=json.loads((root/"attempt-a"/"receipt.json").read_bytes())
                            self.assertIs(receipt["snapshot_rechecked"],True)
                            self.assertEqual(receipt["volume_count"],4)
                            self.assertEqual(receipt["source_manifest_sha256"],pins[1])
                            accounting=json.loads((root/"attempt-a"/"budget.json").read_bytes())
                            self.assertGreater(accounting["accounting"]["scratch_bytes"],0)
                            self.assertEqual(accounting["identity"]["volume_count"],4)
                        if mode in ("solid","disk-multipart"):
                            self.assertEqual(t.index.timeline(t.index.rows[0].url).unknown,(0,1))
                            self.assertNotEqual(t.index.rows[0].digest,t.index.rows[1].digest)
                        self.assertTrue(all(r.status is None for r in t.resource.responses.values()))
                        self.assertTrue(all(r.chronology()[0]=="unknown" for r in t.index.rows.values()))

    def test_retain_failed_incomplete_and_wrong_source_attempts(self):
        mode="solid"; pins,outcome,budget=self.launch(mode)
        changed=json.loads(outcome[1]); changed["records"][0]["payload_hex"]="42"*41
        wrong=("0"*64,*pins[1:])
        with tempfile.TemporaryDirectory() as tmp:
            for n,bad,bad_pins,stop in (
                    ("corrupt",(0,canonical(changed),b"",False),pins,None),
                    ("partial",(71,b'{"partial":',b"",False),pins,None),
                    ("wrong",outcome,wrong,None),
                    ("interrupted",outcome,pins,"retained"),
                    ("staged",outcome,pins,"staged")):
                with self.subTest(case=n):
                    root=Path(tmp)/n; root.mkdir()
                    with self.assertRaises((ValueError,RuntimeError)):
                        prepare(root,"packed","attempt-a",mode,bad_pins,bad,budget,stop=stop)
                    self.assertEqual((root/"attempt-a"/"decoder.json").read_bytes(),bad[1])
                    self.assertIsNone(inspect(root,"packed",mode,pins))
                    if stop!="staged":
                        with self.assertRaises(ValueError):
                            commit(root,"packed","attempt-a",mode,pins)
                    prepare(root,"packed","attempt-b",mode,pins,outcome,budget)
                    self.assertTrue(commit(root,"packed","attempt-b",mode,pins))
                    self.assertEqual(inspect(root,"packed",mode,pins)["attempt"],"attempt-b")
                    self.assertTrue((root/"attempt-a").exists())

    def test_conflicting_publishers_and_repinned_corruption(self):
        mode="solid"; pins,outcome,budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ("attempt-a","attempt-b"):
                prepare(root,"packed",name,mode,pins,outcome,budget)
            self.assertTrue(commit(root,"packed","attempt-a",mode,pins))
            self.assertFalse(commit(root,"packed","attempt-b",mode,pins))
            record=inspect(root,"packed",mode,pins)
            attempt=root/"attempt-a"
            db=attempt/"stage-a"/"temporal"/"captures.sqlite"
            with closing(sqlite3.connect(db)) as con:
                con.execute("UPDATE captures SET status=404 WHERE ordinal=0")
                con.commit()
            for f in record["storage"]["files"]:
                if f["name"]=="temporal/captures.sqlite":
                    data=db.read_bytes(); f.update(size=len(data),sha256=sha(data))
            (root/"commit.json").write_bytes(canonical(record))
            with self.assertRaises(ValueError):
                inspect(root,"packed",mode,pins)
            self.assertTrue((root/"attempt-b"/"receipt.json").exists())

    def test_budget_record_reopen_and_repin_rejection(self):
        mode="solid"; pins,outcome,budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            for case in ("missing","missing-pin","corrupt","recalculated","failed",
                         "expired","wrong-ipc","wrong-source","wrong-total","boolean",
                         "extra-field","noncanonical","raised-limit"):
                with self.subTest(case=case):
                    root=Path(tmp)/case; root.mkdir()
                    prepare(root,"packed","attempt-a",mode,pins,outcome,budget)
                    self.assertTrue(commit(root,"packed","attempt-a",mode,pins))
                    marker=inspect(root,"packed",mode,pins)
                    attempt=root/"attempt-a"
                    path=attempt/"budget.json"; anchor=root/"attempt-a.budget-pin"
                    data=path.read_bytes()
                    self.assertEqual(marker["resource_budget_sha256"],sha(data))
                    if case=="missing":
                        path.rename(attempt/"retained-budget.json")
                    elif case=="missing-pin":
                        anchor.rename(root/"retained-budget-pin")
                    elif case=="corrupt":
                        path.write_bytes(b"{")
                    else:
                        rec=json.loads(data)
                        report=rec["accounting"]
                        if case=="recalculated":
                            report["wall_seconds"]=0
                        elif case=="failed":
                            report["failed"]=True
                        elif case=="expired":
                            report["wall_seconds"]=rec["limits"]["max_wall"]
                        elif case=="wrong-ipc":
                            rec["identity"]["decoder_ipc_sha256"]="0"*64
                        elif case=="wrong-source":
                            rec["identity"]["source_manifest_sha256"]="0"*64
                        elif case=="wrong-total":
                            report["ipc_bytes"]+=1
                        elif case=="boolean":
                            report["stages"][-1]["scratch_entries"]=False
                        elif case=="extra-field":
                            report["unverified"]=0
                        elif case=="raised-limit":
                            rec["limits"]["max_wall"]=26
                        altered=canonical(rec)
                        if case=="noncanonical":
                            altered+=b" "
                        path.write_bytes(altered)
                        # Recalculate all candidate-controlled pins; trusted
                        # parent's independent pin is deliberately unchanged.
                        receipt=attempt/"receipt.json"
                        receipt_record=json.loads(receipt.read_bytes())
                        receipt_record["resource_budget_sha256"]=sha(altered)
                        receipt.write_bytes(canonical(receipt_record))
                        marker["receipt_sha256"]=sha(receipt.read_bytes())
                        marker["resource_budget_sha256"]=sha(altered)
                        (root/"commit.json").write_bytes(canonical(marker))
                        if case!="recalculated":
                            # Even with a changed expected pin, malformed
                            # accounting must independently fail semantics.
                            with self.assertRaises(ValueError):
                                validate_budget(altered,sha(altered),mode,pins,outcome)
                    with self.assertRaises(ValueError):
                        inspect(root,"packed",mode,pins)

    def test_live_budget_missing_failed_expired_and_substitution(self):
        mode="solid"; pins,outcome,budget=self.launch(mode)
        _,other_outcome,other_budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for case,selected in (("missing",JobBudget()),("substituted",other_budget),
                                  ("failed",budget),("expired",budget)):
                with self.subTest(case=case):
                    attempt=root/case; attempt.mkdir()
                    if case=="failed":
                        selected.failed=True
                    if case=="expired":
                        selected.failed=False
                        selected.start-=selected.max_wall+1
                    with self.assertRaises(ValueError):
                        prepare(attempt,"packed","attempt-a",mode,pins,outcome,selected)
                    self.assertTrue((attempt/"attempt-a"/"decoder.json").is_file())
                    self.assertIsNone(inspect(attempt,"packed",mode,pins))
            # Independently observed second job can still be used for recovery.
            recovery=root/"recovery"; recovery.mkdir()
            prepare(recovery,"packed","attempt-b",mode,pins,other_outcome,other_budget)
            self.assertTrue(commit(recovery,"packed","attempt-b",mode,pins))
            self.assertEqual(inspect(recovery,"packed",mode,pins)["attempt"],"attempt-b")

    def test_persistent_cross_job_candidate_substitution_and_recovery(self):
        # Identical source/occurrence/storage identity, distinct actual parent
        # jobs. A complete coherent candidate from another job is not the
        # original attempt, even if every candidate-controlled pin is updated.
        mode="solid"
        pins,outcome,budget=self.launch(mode)
        other_pins,other_outcome,other_budget=self.launch(mode)
        self.assertEqual(pins,other_pins)
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    root.mkdir()
                    first=prepare(root,backend,"attempt-a",mode,pins,outcome,budget)
                    second=prepare(root,backend,"attempt-b",mode,pins,other_outcome,other_budget)
                    self.assertEqual(first,second)
                    a=root/"attempt-a"; b=root/"attempt-b"
                    expected=(root/"attempt-a.budget-pin").read_bytes()
                    other=(root/"attempt-b.budget-pin").read_bytes()
                    self.assertNotEqual(expected,other)
                    self.assertNotEqual(json.loads((a/"budget.json").read_bytes())["job_id"],
                                        json.loads((b/"budget.json").read_bytes())["job_id"])
                    # Retain original artifacts outside the rejected candidate,
                    # rather than deleting them or silently repairing its identity.
                    retained=root/"retained-a"; retained.mkdir()
                    for name in ("decoder.json","diagnostic","status.json","budget.json","receipt.json"):
                        (a/name).rename(retained/name)
                        (a/name).write_bytes((b/name).read_bytes())
                    self.assertEqual((root/"attempt-a.budget-pin").read_bytes(),expected)
                    with self.assertRaises(ValueError):
                        candidate(root,backend,"attempt-a",mode,pins)
                    with self.assertRaises(ValueError):
                        commit(root,backend,"attempt-a",mode,pins)
                    self.assertIsNone(inspect(root,backend,mode,pins))
                    self.assertTrue(commit(root,backend,"attempt-b",mode,pins))
                    winner=inspect(root,backend,mode,pins)
                    self.assertEqual(winner["attempt"],"attempt-b")
                    self.assertEqual(winner["resource_budget_sha256"],other.decode("ascii"))
                    self.assertEqual(sha((retained/"budget.json").read_bytes()),expected.decode("ascii"))
                    # A repinned marker cannot turn the rejected candidate into
                    # the original parent-approved attempt.
                    forged=dict(winner,attempt="attempt-a")
                    marker_path=root/"commit.json"
                    marker_path.rename(root/"retained-winner.json")
                    marker_path.write_bytes(canonical(forged))
                    with self.assertRaises(ValueError):
                        inspect(root,backend,mode,pins)
                    self.assertTrue((root/"attempt-b"/"receipt.json").is_file())

    def test_same_archive_different_volume_manifest_rejected(self):
        # These fixtures deliberately contain the same logical compressed bytes,
        # but four distinct source-volume extents versus one. Source identity
        # cannot be reduced to the concatenated archive SHA-256.
        single,one_outcome,one_budget=self.launch("solid")
        split,split_outcome,split_budget=self.launch("disk-multipart")
        self.assertEqual(single[0],split[0])
        self.assertEqual(single[2],split[2])
        self.assertNotEqual(single[1],split[1])
        self.assertEqual((single[3],split[3]),(1,4))
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend
                    root.mkdir()
                    with self.assertRaises(ValueError):
                        prepare(root,backend,"attempt-a","disk-multipart",
                                single,split_outcome,split_budget)
                    self.assertEqual((root/"attempt-a"/"decoder.json").read_bytes(),split_outcome[1])
                    self.assertIsNone(inspect(root,backend,"disk-multipart",split))
                    prepare(root,backend,"attempt-b","disk-multipart",
                            split,split_outcome,split_budget)
                    self.assertTrue(commit(root,backend,"attempt-b","disk-multipart",split))
                    published=inspect(root,backend,"disk-multipart",split)
                    self.assertEqual(published["source_manifest_sha256"],split[1])
                    self.assertEqual(published["archive_sha256"],single[0])
                    with self.assertRaises(ValueError):
                        inspect(root,backend,"disk-multipart",single)
                    self.assertTrue((root/"attempt-a"/"status.json").is_file())

    def test_publication_io_failure_matrix_and_recovery(self):
        # Actual tiny staged data, injected syscall failures only. Not real
        # device ENOSPC, EIO, or power-loss testing. Never repair in place.
        import storage_decoder_publication_trial as publication
        mode="solid"
        pins,outcome,budget=self.launch(mode)
        other_pins,other_outcome,other_budget=self.launch(mode)
        self.assertEqual(pins,other_pins)
        cases=("partial-marker","file-sync","pre-link-sync","link","post-link-sync")
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                for case in cases:
                    with self.subTest(backend=backend,case=case):
                        root=Path(tmp)/(backend+"-"+case); root.mkdir()
                        prepare(root,backend,"attempt-a",mode,pins,outcome,budget)
                        prepare(root,backend,"attempt-b",mode,pins,other_outcome,other_budget)
                        original={p:p.read_bytes() for p in (root/"attempt-a").rglob("*") if p.is_file()}
                        original[root/"attempt-a.budget-pin"]=(root/"attempt-a.budget-pin").read_bytes()
                        expected=canonical(candidate(root,backend,"attempt-a",mode,pins))
                        def partial(path,data):
                            with path.open("xb") as stream:
                                stream.write(data[:len(data)//2])
                                stream.flush()
                                os.fsync(stream.fileno())
                            raise OSError(errno.ENOSPC,"synthetic partial marker")
                        real_sync=publication.sync_dir
                        sync_calls=[]
                        def sync(path):
                            sync_calls.append(path)
                            if len(sync_calls)==(1 if case=="pre-link-sync" else 2):
                                raise OSError(errno.EIO,"synthetic directory sync failure")
                            return real_sync(path)
                        if case=="partial-marker":
                            fault=patch.object(publication,"put",side_effect=partial)
                        elif case=="file-sync":
                            fault=patch("storage_comparison_trial.os.fsync",
                                        side_effect=OSError(errno.EIO,"synthetic file sync failure"))
                        elif case=="link":
                            fault=patch.object(publication.os,"link",
                                               side_effect=OSError(errno.EIO,"synthetic link failure"))
                        else:
                            fault=patch.object(publication,"sync_dir",side_effect=sync)
                        with fault,self.assertRaises(OSError):
                            commit(root,backend,"attempt-a",mode,pins)
                        prepared=root/"attempt-a.prepared"
                        retained=prepared.read_bytes()
                        self.assertEqual(retained,expected[:len(expected)//2]
                                         if case=="partial-marker" else expected)
                        visible=inspect(root,backend,mode,pins)
                        if case=="post-link-sync":
                            # Visible is not proof of durable commit. Never
                            # remove or overwrite a winner after an uncertain sync.
                            self.assertEqual(visible["attempt"],"attempt-a")
                            self.assertFalse(commit(root,backend,"attempt-b",mode,pins))
                            self.assertEqual(inspect(root,backend,mode,pins),visible)
                        else:
                            self.assertIsNone(visible)
                            self.assertTrue(commit(root,backend,"attempt-b",mode,pins))
                            self.assertEqual(inspect(root,backend,mode,pins)["attempt"],"attempt-b")
                        self.assertEqual(prepared.read_bytes(),retained)
                        for path,data in original.items():
                            self.assertEqual(path.read_bytes(),data)
        print("DECODER_PUBLICATION_IO_FAULT_CASES",len(BACKENDS)*len(cases),flush=True)

    def test_corrupt_visible_marker_is_not_repaired_by_competing_attempt(self):
        mode="solid"
        pins,outcome,budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                with self.subTest(backend=backend):
                    root=Path(tmp)/backend; root.mkdir()
                    prepare(root,backend,"attempt-a",mode,pins,outcome,budget)
                    prepare(root,backend,"attempt-b",mode,pins,outcome,budget)
                    self.assertTrue(commit(root,backend,"attempt-a",mode,pins))
                    marker_path=root/"commit.json"
                    corrupt=b'{"incomplete":'
                    marker_path.write_bytes(corrupt)
                    with self.assertRaises(ValueError):
                        inspect(root,backend,mode,pins)
                    self.assertFalse(commit(root,backend,"attempt-b",mode,pins))
                    self.assertEqual(marker_path.read_bytes(),corrupt)
                    with self.assertRaises(ValueError):
                        inspect(root,backend,mode,pins)
                    self.assertEqual(json.loads((root/"attempt-b.prepared").read_bytes())["attempt"],
                                     "attempt-b")
                    self.assertTrue((root/"attempt-a"/"receipt.json").is_file())

    def test_committed_marker_requires_original_prepared_link(self):
        mode="solid"
        pins,outcome,budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            for backend in BACKENDS:
                for case in ("copy","missing","extra-link","symlink"):
                    with self.subTest(backend=backend,case=case):
                        root=Path(tmp)/(backend+"-"+case); root.mkdir()
                        prepare(root,backend,"attempt-a",mode,pins,outcome,budget)
                        self.assertTrue(commit(root,backend,"attempt-a",mode,pins))
                        published=inspect(root,backend,mode,pins)
                        p=root/"commit.json"; q=root/"attempt-a.prepared"
                        data=p.read_bytes()
                        self.assertEqual(p.stat().st_ino,q.stat().st_ino)
                        if case=="copy":
                            p.rename(root/"retained-marker")
                            p.write_bytes(data)
                        elif case=="missing":
                            q.rename(root/"retained-prepared")
                        elif case=="extra-link":
                            os.link(p,root/"extra-link")
                        else:
                            p.rename(root/"retained-marker")
                            p.symlink_to(q.name)
                        self.assertEqual(p.read_bytes(),data)
                        self.assertEqual(canonical(candidate(root,backend,"attempt-a",mode,pins)),
                                         canonical(published))
                        with self.assertRaises(ValueError):
                            inspect(root,backend,mode,pins)

    def test_checked_read_rejects_leaf_replacement_and_growth(self):
        from storage_decoder_publication_trial import bounded_read
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for case in ("replacement","growth","fifo","symlink"):
                with self.subTest(case=case):
                    p=root/case
                    p.write_bytes(b"abc")
                    retained=root/(case+".retained")
                    real_open=os.open
                    def changed(path,flags,*args,**kwargs):
                        if case=="growth":
                            with p.open("ab") as stream:
                                stream.write(b"x"*32)
                        else:
                            p.rename(retained)
                            if case=="fifo":
                                os.mkfifo(p)
                            elif case=="symlink":
                                p.symlink_to(retained.name)
                            else:
                                p.write_bytes(b"abc")
                        return real_open(path,flags,*args,**kwargs)
                    baseline=len(os.listdir("/proc/self/fd"))
                    with patch("storage_decoder_publication_trial.os.open",side_effect=changed):
                        with self.assertRaises((OSError,ValueError)):
                            bounded_read(p,3)
                    self.assertEqual(len(os.listdir("/proc/self/fd")),baseline)

    def test_marker_replacement_during_semantic_verification(self):
        import storage_decoder_publication_trial as publication
        mode="solid"
        pins,outcome,budget=self.launch(mode)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            prepare(root,"packed","attempt-a",mode,pins,outcome,budget)
            self.assertTrue(commit(root,"packed","attempt-a",mode,pins))
            p=root/"commit.json"
            data=p.read_bytes()
            real_candidate=publication.candidate
            def changed(*args,**kwargs):
                result=real_candidate(*args,**kwargs)
                p.rename(root/"retained-marker")
                p.write_bytes(data)
                return result
            with patch.object(publication,"candidate",side_effect=changed):
                with self.assertRaises(ValueError):
                    inspect(root,"packed",mode,pins)
            self.assertEqual(p.read_bytes(),data)
