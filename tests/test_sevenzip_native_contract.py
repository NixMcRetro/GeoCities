"""C4A synthetic transcripts; real tiny fixed fixture bytes, not native capture."""
import copy
import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import test_sevenzip_decoder_trial as decoder
from sevenzip_budget_record import canonical, sha
from sevenzip_native_contract import (Anchor, CONTROLS, DESCRIPTORS, PINS, PACKET_SHA,
                                      record, validate)
from sevenzip_native_retention import retain, reopen, completion, MARKER, RECEIPT
from test_sevenzip_containment_evidence import records
from storage_comparison_trial import BACKENDS
from storage_decoder_publication_trial import contained_preflight, contained_retained_preflight


def fixture_context(job="1"*32):
    def group(inode):
        return dict(mount_id=12, device=3, inode=inode)
    return dict(job_id=job, invocation_id="2"*32, boot_id="3"*32,
                clock="CLOCK_MONOTONIC", group=group(42),
                descriptors={k: group(i+100) for i,k in enumerate(sorted(DESCRIPTORS))},
                supervisor=dict(pid=1000, start_ticks=1),
                watchdog=dict(pid=1001, start_ticks=2), source_tree="4"*40,
                oracle_sha256="5"*64, implementation=dict.fromkeys(
                    ("launcher","supervisor","watchdog","prepare_adapter"), "6"*64),
                controls=CONTROLS.copy())


def transcript(c, kind):
    def snap(cpu, running=False, pid=None):
        return dict(before=c["group"], after=c["group"],
                    descriptors_before=c["descriptors"], descriptors_after=c["descriptors"],
                    controls=CONTROLS.copy(), records={k: v.decode("ascii") for k,v in
                        records(cpu=cpu, current=int(running), populated=int(running)).items()},
                    membership=dict.fromkeys(("cgroup.procs", "cgroup.threads"),
                                             str(pid)+"\n" if running else ""),
                    memory={"memory.current": "0\n", "memory.peak": "0\n"})
    deadline = 8_000_000_100
    def event(op, ns, **kw):
        return dict(op=op, ns=ns, **kw)
    def stage(name, pid, base, cpu, code, signal=0, end=None):
        worker = dict(pid=pid, start_ticks=pid)
        launcher = dict(pid=pid+100, start_ticks=pid-1)
        end = base+1000 if end is None else end
        return [event("release", base, stage=name, worker=worker, parent=launcher,
                      launcher=launcher, launcher_parent=c["supervisor"],
                      atomic=True, member_verified=True, descriptor_policy=True,
                      stage_policy_ready=True, sealed_packet_sha256=(
                          None if name=="prepare" else PACKET_SHA), snapshot=snap(cpu, True, pid)),
                event("reap", end, stage=name, worker=worker, launcher=launcher, signal=signal, code=code),
                event("drain", end+100, stage=name, snapshot=snap(cpu+10))]
    prep_fail = kind=="preparation-failed"
    t = [event("baseline", 0, snapshot=snap(0)),
         event("arm", 150, watchdog=c["watchdog"], kill_descriptor=c["descriptors"]["cgroup.kill"],
               deadline_origin_ns=100, deadline_ns=deadline)]
    t += stage("prepare", 1002, 200, 0, 42 if prep_fail else 0)
    cpu = 10
    action = 1500
    if kind not in ("preparation-failed","transition-packet-rejected"):
        t += [event("transition", 1400, packet_sha256=PACKET_SHA,
                    archive_sha256=PINS[0], manifest_sha256=PINS[1])]
        timeout = kind=="deadline-rejected"
        t += stage("decode", 1003, 1500, 10, None if timeout else 0,
                   9 if timeout else 0, deadline+200 if timeout else None)
        cpu = 20
        action = deadline+100 if timeout else 2700
    report_ns = max(action,t[-1]["ns"])+100
    t += [event("watchdog", report_ns, watchdog=c["watchdog"],
                kill_descriptor=c["descriptors"]["cgroup.kill"], deadline_ns=deadline,
                action="deadline-kill" if kind=="deadline-rejected" else "drained",
                action_ns=action, first_cpu_usec=0, last_cpu_usec=cpu, samples=10),
          event("terminal", report_ns+100, snapshot=snap(cpu)),
          event("cleanup", report_ns+200, scratch_removed=True, leaf_removed=True,
                watchdog_joined=True, unit_collected=True)]
    return copy.deepcopy(t)


class NativeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        decoder.DecoderTrial.setUpClass()
        if not os.environ.get("GEOCITIES_7ZZ"):
            if os.environ.get("GEOCITIES_REQUIRE_7ZZ") == "1":
                raise RuntimeError("Required oracle missing")
            raise unittest.SkipTest("Optional pinned oracle absent")
        class Capture(decoder.DecoderTrial):
            def run_process(self, args, *a, **kw):
                result = super().run_process(args, *a, **kw)
                if args[0]=="prepare":
                    self.preparation = result
                return result
        worker = Capture()
        result = worker.launch_worker("external-solid", timeout=15)
        worker.accept_result("external-solid", *result)
        cls.packet = worker.preparation[1]
        cls.ipc = result[1]

    def job(self, kind="completed-diagnostic", job="1"*32):
        c = fixture_context(job)
        t = transcript(c,kind)
        artifacts = {"prepare.packet": self.packet, "prepare.diagnostic": b""}
        if kind=="transition-packet-rejected":
            artifacts["prepare.packet"] += b"\0"
        if kind not in ("preparation-failed","transition-packet-rejected"):
            artifacts |= {"decode.ipc": self.ipc if kind=="completed-diagnostic" else b'{"partial":',
                          "decode.diagnostic": b""}
        raw = record(c,t,artifacts)
        return Anchor(job,sha(canonical(c)),sha(raw)),raw,artifacts

    def repin(self, anchor, parsed, artifacts):
        raw = canonical(parsed)
        return validate(raw,replace(anchor,receipt_sha256=sha(raw)),artifacts)

    def test_success_and_four_failure_classifications(self):
        for kind in ("completed-diagnostic","preparation-failed","transition-packet-rejected",
                     "deadline-rejected","decoder-rejected"):
            with self.subTest(kind=kind):
                a,raw,files = self.job(kind)
                out = validate(raw,a,files)
                self.assertEqual(out["classification"],kind)
                self.assertIs(out["live_publication_authorised"],False)

    def test_independent_context_and_receipt_binding(self):
        a,raw,files = self.job()
        for field in ("invocation_id","boot_id","oracle_sha256"):
            parsed = json.loads(raw)
            parsed["context"][field] = "9"*len(parsed["context"][field])
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.repin(a,parsed,files)
        with self.assertRaises(ValueError):
            validate(raw,replace(a,job_id="9"*32),files)
        with self.assertRaises(ValueError):
            validate(raw+b" ",a,files)

    def test_missing_observations_identity_counter_and_deadline_drift(self):
        a,raw,files = self.job()
        def mutate(i, field, value):
            p = json.loads(raw)
            p["trace"][i][field] = value
            return p
        cases = [mutate(1,"deadline_ns",9_000_000_100),
                 mutate(2,"atomic",False),mutate(2,"member_verified",False),
                 mutate(2,"parent",dict(pid=1000,start_ticks=1)),
                 mutate(2,"launcher_parent",dict(pid=999,start_ticks=1)),
                 mutate(3,"worker",dict(pid=999,start_ticks=1)),
                 mutate(5,"packet_sha256","0"*64),mutate(6,"stage","prepare"),
                 mutate(6,"sealed_packet_sha256","0"*64),
                 mutate(9,"deadline_ns",9_000_000_100),mutate(11,"leaf_removed",False)]
        p = json.loads(raw)
        p["trace"][6]["snapshot"]["descriptors_after"]["cpu.stat"]["inode"] += 1
        cases.append(p)
        p = json.loads(raw)
        p["trace"][6]["snapshot"]["records"]["cpu.stat"] = "usage_usec 0\n"
        cases.append(p)
        p = json.loads(raw)
        p["trace"][6]["snapshot"]["records"].pop("memory.events")
        cases.append(p)
        p = json.loads(raw)
        p["trace"][6]["snapshot"]["membership"]["cgroup.threads"] = "999\n"
        cases.append(p)
        p = json.loads(raw)
        p["trace"][6]["snapshot"]["memory"]["memory.peak"] = "999999999\n"
        cases.append(p)
        p = json.loads(raw)
        del p["trace"][5]
        cases.append(p)
        for i,p in enumerate(cases):
            with self.subTest(case=i),self.assertRaises(ValueError):
                self.repin(a,p,files)

    def test_failed_prepare_and_partial_decode_cannot_be_promoted(self):
        for kind in ("preparation-failed","transition-packet-rejected","deadline-rejected"):
            a,raw,files = self.job(kind)
            p = json.loads(raw)
            p["scope"] = "live"
            with self.assertRaises(ValueError):
                self.repin(a,p,files)
            p = json.loads(raw)
            p["live_publication_authorised"] = True
            with self.assertRaises(ValueError):
                self.repin(a,p,files)
        a,raw,files = self.job("deadline-rejected")
        p = json.loads(raw)
        p["trace"][9]["action_ns"] -= 101
        with self.assertRaises(ValueError):
            self.repin(a,p,files)
        a,raw,files = self.job()
        files["prepare.packet"] += b"\0"
        with self.assertRaises(ValueError):
            validate(raw,a,files)
        # A fully repinned packet still cannot be used for the successful transition.
        changed = record(json.loads(raw)["context"],json.loads(raw)["trace"],files)
        with self.assertRaises(ValueError):
            validate(changed,replace(a,receipt_sha256=sha(changed)),files)

    def test_retention_success_rejection_and_fresh_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            failure = self.job("deadline-rejected")
            retain(root,*failure)
            old = root/("diagnostic-"+failure[0].job_id)
            old_bytes = {p.name:p.read_bytes() for p in old.iterdir()}
            self.assertEqual(reopen(root,failure[0])["classification"],"deadline-rejected")
            interrupted = self.job(job="7"*32)
            with self.assertRaises(RuntimeError):
                retain(root,*interrupted,stop="prepare.packet")
            with self.assertRaises(ValueError):
                reopen(root,interrupted[0])
            with self.assertRaises(FileExistsError):
                retain(root,*interrupted)
            fresh = self.job(job="8"*32)
            retain(root,*fresh)
            self.assertEqual(reopen(root,fresh[0])["classification"],"completed-diagnostic")
            self.assertEqual({p.name:p.read_bytes() for p in old.iterdir()},old_bytes)

    def test_retained_repin_link_extra_and_missing_rejected(self):
        a,raw,files = self.job()
        for kind in ("repin","symlink","hardlink","extra","missing"):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                retain(root,a,raw,files)
                path = root/("diagnostic-"+a.job_id)
                target = path/"prepare.packet"
                if kind=="repin":
                    changed = files | {"prepare.packet":self.packet+b"\0"}
                    target.write_bytes(changed["prepare.packet"])
                    (path/MARKER).write_bytes(completion(a,{RECEIPT:raw}|changed))
                elif kind=="symlink":
                    target.rename(root/"saved")
                    target.symlink_to(root/"saved")
                elif kind=="hardlink":
                    os.link(target,root/"alias")
                elif kind=="extra":
                    (path/"extra").write_bytes(b"")
                else:
                    target.unlink()
                with self.assertRaises(ValueError):
                    reopen(root,a)

    def test_diagnostic_anchor_refused_by_all_model_publication_paths(self):
        a,raw,files = self.job()
        with tempfile.TemporaryDirectory() as tmp,patch(
                "storage_decoder_publication_trial.normalised.stage") as stage:
            root = Path(tmp)
            retain(root,a,raw,files)
            for backend in BACKENDS:
                for operation in ("prepare","commit","inspect"):
                    with self.assertRaises(ValueError):
                        contained_preflight(operation,backend,raw,a,b"", "external-solid",
                                            PINS,(0,self.ipc,b"",False))
                    with self.assertRaises(ValueError):
                        contained_retained_preflight(operation,backend,root,a,"external-solid",PINS)
            stage.assert_not_called()
