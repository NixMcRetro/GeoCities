"""Dedicated large synthetic catalogue benchmark; included in full discovery."""
import json
from contextlib import closing
import sqlite3
from time import perf_counter
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from geocities_rebuild import catalogue
from geocities_rebuild.catalogue import (build_catalogue, benchmark, open_catalogue, file_digest,
    resumable_stage, verify_completed_stage, publish_stage)
from test_catalogue import fixture


def _filesystem_free(path):
    import os
    st = os.statvfs(path)
    return dict(available_bytes=st.f_bavail*st.f_frsize,
                available_inodes=st.f_favail if st.f_files>0 and st.f_favail>=0 else None)


def _filesystem_minimum(samples):
    inodes = [s["available_inodes"] for s in samples if s["available_inodes"] is not None]
    return dict(available_bytes=min(s["available_bytes"] for s in samples),
                available_inodes=min(inodes) if len(inodes)==len(samples) else None)


def _filesystem_consumption(baseline, minimum):
    return {key: max(0, baseline[key]-minimum[key])
            if baseline[key] is not None and minimum[key] is not None else None
            for key in baseline}


def _tracked_incremental_allowances():
    """Named logical component ceilings by phase, not a disk-space bound.

    Retained inputs already occupy disk before the incremental baseline.
    Journal/sort scratch, filesystem allocation and safety margins are
    deliberately unquantified here. A final publication cap cannot bound
    earlier construction, and the listed ceilings need not be jointly
    admissible as a sealed publication.
    """
    from geocities_rebuild import catalogue_queries as cq
    packet = cq.MAX_APPEND_PAYLOAD_BYTES + cq.MAX_APPEND_PACKET_BYTES
    candidate = cq.MAX_CANDIDATE_DATABASE
    reconstruction = (cq.MAX_INTEGRATION_PAYLOAD_BYTES + cq.MAX_REGEN_BYTES
                      + cq.MAX_INTEGRATION_MANIFEST_BYTES + catalogue.MAX_VALUE)
    final_catalogue = catalogue.MAX_DATABASE + catalogue.MAX_MARKER
    inventory = cq.MAX_PRESENTATION_INVENTORY
    dependency = cq.MAX_DEPENDENCY_DATABASE + 65536  # receipt read ceiling
    return dict(
        append=packet,
        candidate=packet+candidate,
        integration=packet+candidate+cq.integration_scratch_bytes()+catalogue.MAX_VALUE,
        catalogue=packet+candidate+reconstruction+final_catalogue,
        inventory=packet+candidate+reconstruction+final_catalogue+inventory,
        renewal=packet+candidate+reconstruction+final_catalogue+inventory+dependency
                +cq.MAX_SOURCE_SPOOL_BYTES,
        seal=packet+candidate+reconstruction+final_catalogue+inventory+dependency
             +2*cq.MAX_PUBLICATION_SEAL)


def _sqlite_page_observations(db):
    """Read-only physical page attribution shared by all storage versions."""
    page_size = db.execute("PRAGMA page_size").fetchone()[0]
    page_count = db.execute("PRAGMA page_count").fetchone()[0]
    freelist_count = db.execute("PRAGMA freelist_count").fetchone()[0]
    # Optional diagnostic; dbstat omits freelist and management pages.
    objects = None
    if db.execute("SELECT sqlite_compileoption_used('ENABLE_DBSTAT_VTAB')").fetchone()[0]:
        objects = {name: dict(pages=pages,allocated_bytes=allocated,
                              payload_bytes=payload,unused_bytes=unused)
                   for name,pages,allocated,payload,unused in db.execute(
            "SELECT name,COUNT(*),SUM(pgsize),SUM(payload),SUM(unused) "
            "FROM dbstat GROUP BY name ORDER BY name")}
    unattributed = (None if objects is None else page_size*page_count
                    -sum(o["allocated_bytes"] for o in objects.values()))
    return dict(page_size=page_size,page_count=page_count,
                object_pages=objects,unattributed_page_bytes=unattributed,
                freelist_count=freelist_count,
                freelist_bytes=freelist_count*page_size,
                other_page_bytes=(None if unattributed is None else
                                  unattributed-freelist_count*page_size))


def _dependency_storage_observations(database):
    """Post-verification read-only telemetry, outside timed phases.

    Reconstruct canonical renewal event lengths from sealed source rows and
    stored reference JSON. No new trust in receipts, no payload reread.
    """
    from geocities_rebuild import catalogue_queries as cq
    from geocities_rebuild.catalogue import packed
    def event_bytes(event):
        return len(packed(event).encode("ascii"))
    with closing(sqlite3.connect(database.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        refs, raw_bytes, largest_ref = db.execute(
            "SELECT COUNT(*),COALESCE(SUM(length(CAST(raw AS BLOB))),0),"
            "COALESCE(MAX(length(CAST(raw AS BLOB))),0) FROM refs").fetchone()
        sources, source_event_bytes, largest_source_event = 0, 0, 0
        for identity,payload,kind,coverage,charset,count in db.execute(
                "SELECT identity,payload,kind,coverage,charset,references_count FROM sources"):
            lengths = (
                event_bytes(dict(event="source-start",source_identity=identity,
                                 payload_sha256=payload,kind=kind)),
                event_bytes(dict(event="source-end",source_identity=identity,
                                 coverage=coverage,references=count,charset=charset)))
            sources += 1
            source_event_bytes += sum(lengths)
            largest_source_event = max(largest_source_event,*lengths)
        end_bytes = event_bytes(dict(event="build-end",protocol=cq.DEPENDENCY_VERSION,
                                     sources=sources,references=refs))
        postings,key_bytes = db.execute(
            "SELECT COUNT(*),COALESCE(SUM(length(CAST(host AS BLOB))+length(path)),0) "
            "FROM probes").fetchone()
        distinct_keys, distinct_key_bytes = db.execute(
            "SELECT COUNT(*),COALESCE(SUM(key_bytes),0) FROM "
            "(SELECT length(CAST(host AS BLOB))+length(path) AS key_bytes "
            "FROM probes GROUP BY mode,host,path)").fetchone()
        source_identity_bytes = db.execute(
            "SELECT COALESCE(SUM(length(CAST(source AS BLOB))),0) FROM refs").fetchone()[0]
        page_observations = _sqlite_page_observations(db)
        return dict(sources=sources,references=refs,reference_event_bytes=raw_bytes,
                    source_event_bytes=source_event_bytes,build_end_event_bytes=end_bytes,
                    total_canonical_event_bytes=raw_bytes+source_event_bytes+end_bytes,
                    max_event_bytes=max(largest_ref,largest_source_event,end_bytes),
                    probe_postings=postings,probe_host_and_path_bytes=key_bytes,
                    distinct_probe_keys=distinct_keys,
                    distinct_probe_host_and_path_bytes=distinct_key_bytes,
                    reference_source_identity_bytes=source_identity_bytes,
                    **page_observations)


class CatalogueScaleTest(unittest.TestCase):
    def test_dependency_storage_observations(self):
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue import packed
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"dependencies.sqlite3"
            identity="a"*64+":0"
            skipped="a"*64+":1"
            source=dict(event="source-start",source_identity=identity,
                        payload_sha256="b"*64,kind="html")
            reference=dict(event="reference",source_identity=identity,ordinal=1,
                           ref="caf\u00e9.gif",target="http://example.com/caf\u00e9.gif",
                           role="src",charset="utf-8",tier="not-captured",
                           method="not-captured",selected_identity=None,
                           selected_sha256=None,cross_archive_only=False)
            end=dict(event="source-end",source_identity=identity,
                     coverage="parser-complete",references=1,charset="utf-8")
            skipped_start=dict(event="source-start",source_identity=skipped,
                               payload_sha256="c"*64,kind="css")
            skipped_end=dict(event="source-end",source_identity=skipped,
                             coverage="skipped-text-limit",references=0,charset=None)
            build_end=dict(event="build-end",protocol=cq.DEPENDENCY_VERSION,
                           sources=2,references=1)
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript(cq.DEPENDENCY_SCHEMA)
                db.executemany("INSERT INTO sources VALUES(?,?,?,?,?,?)",[
                    (identity,"b"*64,"html","parser-complete","utf-8",1),
                    (skipped,"c"*64,"css","skipped-text-limit",None,0)])
                db.execute("INSERT INTO refs VALUES(?,?,?,?,?)",
                           (1,identity,1,"indexed",packed(reference)))
                keys=[(0,"example.com",b"/caf\xc3\xa9.gif",1),
                      (1,"example.com",b"/caf\xc3\xa9.gif",1)]
                db.executemany("INSERT INTO probes VALUES(?,?,?,?)",keys)
            before=file_digest(path)
            result=_dependency_storage_observations(path)
            lengths=[len(packed(event).encode("ascii")) for event in
                     (source,reference,end,skipped_start,skipped_end,build_end)]
            self.assertEqual(result["total_canonical_event_bytes"],sum(lengths))
            self.assertEqual(result["reference_event_bytes"],lengths[1])
            self.assertEqual(result["source_event_bytes"],sum(lengths[i] for i in (0,2,3,4)))
            self.assertEqual(result["build_end_event_bytes"],lengths[-1])
            self.assertEqual(result["max_event_bytes"],max(lengths))
            self.assertEqual(result["probe_postings"],len(keys))
            self.assertEqual(result["probe_host_and_path_bytes"],
                             sum(len(host.encode("ascii"))+len(key) for _,host,key,_ in keys))
            self.assertEqual(result["page_size"]*result["page_count"],path.stat().st_size)
            self.assertEqual(result["distinct_probe_keys"],2)
            self.assertEqual(result["distinct_probe_host_and_path_bytes"],
                             result["probe_host_and_path_bytes"])
            self.assertEqual(result["reference_source_identity_bytes"],len(identity))
            if result["object_pages"] is not None:
                self.assertIn("probes",result["object_pages"])
                self.assertIn("refs",result["object_pages"])
                self.assertGreaterEqual(result["unattributed_page_bytes"],0)
                self.assertEqual(sum(o["allocated_bytes"] for o in result["object_pages"].values())
                                 +result["unattributed_page_bytes"],path.stat().st_size)
            self.assertEqual(file_digest(path),before)
            # Repeat one exact probe key at a second reference ID. Distinct
            # mode/host/path count must stay unchanged while postings grow.
            with closing(sqlite3.connect(path)) as db, db:
                other=dict(reference,ordinal=2)
                db.execute("INSERT INTO refs VALUES(?,?,?,?,?)",(2,identity,2,"indexed",packed(other)))
                db.execute("UPDATE sources SET references_count=2 WHERE identity=?",(identity,))
                db.execute("INSERT INTO probes VALUES(?,?,?,?)",(*keys[0][:3],2))
            before=file_digest(path)
            duplicate=_dependency_storage_observations(path)
            self.assertEqual(duplicate["distinct_probe_keys"],2)
            self.assertEqual(duplicate["probe_postings"],3)
            self.assertEqual(duplicate["distinct_probe_host_and_path_bytes"],
                             result["distinct_probe_host_and_path_bytes"])
            self.assertEqual(duplicate["reference_source_identity_bytes"],2*len(identity))
            self.assertEqual(file_digest(path),before)

    def test_tracked_incremental_allowances(self):
        from geocities_rebuild import catalogue_queries as cq
        plan = _tracked_incremental_allowances()
        self.assertEqual(plan["append"], cq.MAX_APPEND_PAYLOAD_BYTES+cq.MAX_APPEND_PACKET_BYTES)
        self.assertEqual(plan["candidate"]-plan["append"], cq.MAX_CANDIDATE_DATABASE)
        self.assertEqual(plan["integration"]-plan["candidate"],
                         cq.integration_scratch_bytes()+catalogue.MAX_VALUE)
        self.assertEqual(plan["inventory"]-plan["catalogue"], cq.MAX_PRESENTATION_INVENTORY)
        self.assertEqual(plan["renewal"]-plan["inventory"],
                         cq.MAX_DEPENDENCY_DATABASE+65536+cq.MAX_SOURCE_SPOOL_BYTES)
        self.assertEqual(plan["seal"]-plan["inventory"],
                         cq.MAX_DEPENDENCY_DATABASE+65536+2*cq.MAX_PUBLICATION_SEAL)
        self.assertGreater(plan["catalogue"], cq.MAX_PUBLICATION_BYTES)
        with patch.object(cq,"MAX_CANDIDATE_DATABASE",cq.MAX_CANDIDATE_DATABASE+4096):
            changed = _tracked_incremental_allowances()
        self.assertEqual(changed["append"], plan["append"])
        for phase in set(plan)-{"append"}:
            self.assertEqual(changed[phase]-plan[phase],4096)

    def test_filesystem_sample_accounting(self):
        baseline = dict(available_bytes=1000, available_inodes=100)
        minimum = _filesystem_minimum([baseline, dict(available_bytes=750, available_inodes=90),
                                      dict(available_bytes=900, available_inodes=80)])
        self.assertEqual(minimum, dict(available_bytes=750, available_inodes=80))
        self.assertEqual(_filesystem_consumption(baseline, minimum),
                         dict(available_bytes=250, available_inodes=20))
        self.assertEqual(_filesystem_consumption(baseline,
                         dict(available_bytes=1100, available_inodes=None)),
                         dict(available_bytes=0, available_inodes=None))
        self.assertIsNone(_filesystem_minimum([baseline,
                          dict(available_bytes=900, available_inodes=None)])["available_inodes"])

    def test_beyond_pilot_record_scale(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); root=base/"input"; fixture(root,120000,800000)
            report=build_catalogue(root,base/"catalogue")
            self.assertEqual(report["counts"]["records"],120000)
            self.assertEqual(report["counts"]["missing"],800000)
            out = base/"catalogue"
            database = out/"catalogue.sqlite3"
            marker_path = out/"complete.json"
            marker = json.loads(marker_path.read_text())
            started = perf_counter()
            report["benchmark"] = benchmark(
                out, expected_manifest_sha256=report["source_manifest_sha256"],
                expected_database_sha256=report["database_sha256"])
            report["sealed_reopen_and_lookup_seconds"] = round(perf_counter()-started, 4)
            self.assertEqual(file_digest(database), report["database_sha256"])
            self.assertEqual(json.loads(marker_path.read_text()), marker)
            # Synthetic fixture only: emulate the previous unsealed header and
            # marker after sealed verification, then verify without reimport.
            database.chmod(0o600)
            with closing(sqlite3.connect(database)) as db, db:
                db.execute("PRAGMA application_id=0")
                db.execute("PRAGMA user_version=0")
            marker.pop("catalogue_version")
            marker.pop("database_sha256")
            marker_path.write_text(json.dumps(marker))
            legacy_digest = file_digest(database)
            started = perf_counter()
            with closing(open_catalogue(
                    out, legacy_manifest=root/"manifest.json",
                    expected_manifest_sha256=report["source_manifest_sha256"])) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM occurrences").fetchone(),
                                 (120000,))
                self.assertEqual(db.execute("SELECT COUNT(*) FROM missing").fetchone(),
                                 (800000,))
            report["legacy_reopen_seconds"] = round(perf_counter()-started, 4)
            self.assertEqual(file_digest(database), legacy_digest)
            self.assertEqual(json.loads(marker_path.read_text()), marker)
            self.assertTrue(all(v["indexed_search"] for v in report["benchmark"]["queries"].values()))
            # Reuse the same deterministic source instead of generating a second
            # large manifest. Simulate interruption after a committed midpoint.
            stage, published = base/"stage", base/"published"
            pins = dict(expected_manifest_sha256=report["source_manifest_sha256"],
                        expected_summary_sha256=file_digest(root/"summary.json"))
            original_commit = catalogue.commit_stage_batch
            class Midpoint(Exception):
                pass
            def interrupt_after_commit(db, state, processed, complete=False):
                next_state = original_commit(db, state, processed, complete)
                if processed >= 460000 and not complete:
                    raise Midpoint()
                return next_state
            started = perf_counter()
            with patch("geocities_rebuild.catalogue.commit_stage_batch", interrupt_after_commit):
                with self.assertRaises(Midpoint):
                    resumable_stage(root, stage, **pins)
            interrupted_seconds = perf_counter()-started
            with closing(sqlite3.connect(stage/"stage.sqlite3")) as db:
                midpoint = catalogue.stage_checkpoint(db)["processed"]
            self.assertEqual(midpoint, 460000)
            midpoint_bytes = (stage/"stage.sqlite3").stat().st_size
            started = perf_counter()
            staged = resumable_stage(root, stage, resume=True, **pins)
            resumed_seconds = perf_counter()-started
            self.assertEqual(staged["previously_committed"], midpoint)
            self.assertEqual(staged["counts"], report["counts"])
            started = perf_counter()
            verified = verify_completed_stage(root, stage, **pins)
            verification_seconds = perf_counter()-started
            started = perf_counter()
            published_report = publish_stage(root, stage, published, **pins)
            publication_seconds = perf_counter()-started
            self.assertEqual(published_report["source_stage_sha256"], verified["stage_sha256"])
            self.assertEqual(file_digest(stage/"stage.sqlite3"), verified["stage_sha256"])
            started = perf_counter()
            published_benchmark = benchmark(
                published, expected_manifest_sha256=pins["expected_manifest_sha256"],
                expected_database_sha256=published_report["database_sha256"])
            published_reopen_seconds = perf_counter()-started
            self.assertTrue(all(v["indexed_search"] for v in published_benchmark["queries"].values()))
            # Both baseline and new catalogue were checked against the same
            # independently pinned source. Retained files are counted once per
            # inode (the completion and prepared markers share an inode).
            retained = {}
            for directory in (stage, published):
                for file in directory.iterdir():
                    st = file.stat()
                    retained[(st.st_dev, st.st_ino)] = (st.st_size, st.st_blocks*512)
            report["resumable"] = dict(
                committed_midpoint=midpoint, midpoint_database_bytes=midpoint_bytes,
                interrupted_seconds=round(interrupted_seconds,4),
                resumed_seconds=round(resumed_seconds,4),
                independent_verify_seconds=round(verification_seconds,4),
                publication_seconds=round(publication_seconds,4),
                published_reopen_seconds=round(published_reopen_seconds,4),
                stage_database_bytes=(stage/"stage.sqlite3").stat().st_size,
                published_database_bytes=published_report["database_bytes"],
                retained_unique_file_bytes=sum(v[0] for v in retained.values()),
                retained_unique_allocated_bytes=sum(v[1] for v in retained.values()),
                stage_sha256=verified["stage_sha256"],
                published_sha256=published_report["database_sha256"],
                published_benchmark=published_benchmark)
            import resource
            report["peak_process_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            print("SQLITE_CATALOGUE_SCALE "+json.dumps(report,sort_keys=True),flush=True)

    def test_incremental_publication_against_clean_benchmark(self):
        """Moderate synthetic end-to-end comparison, not a native-scale claim."""
        self._incremental_publication_profile(512,16,1,"moderate")

    def test_incremental_publication_larger_capacity(self):
        """More files, denser references, still within production pilot caps."""
        self._incremental_publication_profile(4096,64,3,"larger",compare_storage=True,adaptive_storage=True)

    def test_incremental_publication_expanded_capacity(self):
        """Cross the ordinary text-source, reference and inventory count caps."""
        from geocities_rebuild import catalogue_queries as cq
        pages, new_pages, repeats = 8192, 2048, 6
        expected_refs = pages*(2*repeats+1)+pages//4+2*new_pages
        self.assertGreater(pages+new_pages, cq.MAX_DEPENDENCY_SOURCES)
        self.assertGreater(expected_refs, cq.MAX_DEPENDENCY_REFERENCES)
        self.assertGreater(pages+new_pages+9+2, cq.MAX_PRESENTATION_FILES)
        with cq.synthetic_capacity_profile("synthetic-expanded"):
            self._incremental_publication_profile(pages,new_pages,repeats,"expanded")
        self.assertEqual(cq.synthetic_capacity_limits()["profile"], "synthetic-default")

    def test_incremental_publication_dense_capacity(self):
        """Increase reference density and cross the earlier expanded count caps."""
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.international_pilot import MAX_ENTRIES
        pages, new_pages, repeats = 9216, 4096, 10
        expected_refs = pages*(2*repeats+1)+pages//4+2*new_pages
        self.assertLessEqual(pages+1, MAX_ENTRIES)
        self.assertLessEqual(new_pages+8, MAX_ENTRIES)
        with cq.synthetic_capacity_profile("synthetic-expanded"):
            previous = cq.synthetic_capacity_limits()
            self.assertGreater(pages+new_pages, previous["dependency_sources"])
            self.assertGreater(expected_refs, previous["dependency_references"])
            self.assertGreater(pages+new_pages+9+2, previous["presentation_files"])
        with cq.synthetic_capacity_profile("synthetic-dense"):
            self._incremental_publication_profile(pages,new_pages,repeats,"dense",compare_storage=True,adaptive_storage=True)
        self.assertEqual(cq.synthetic_capacity_limits()["profile"], "synthetic-default")

    def test_incremental_publication_near_ceiling(self):
        """Approach the existing dense count ceilings without raising any limit."""
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.international_pilot import MAX_ENTRIES
        pages, new_pages, repeats = 9216, 4608, 11
        expected_refs = pages*(2*repeats+1)+pages//4+2*new_pages
        self.assertEqual(expected_refs,223488)
        self.assertLessEqual(pages+1,MAX_ENTRIES)
        self.assertLessEqual(new_pages+8,MAX_ENTRIES)
        with cq.synthetic_capacity_profile("synthetic-dense"):
            limits = cq.synthetic_capacity_limits()
            self.assertGreater(expected_refs,204032)
            self.assertGreater(pages+new_pages,13312)
            self.assertLessEqual(expected_refs,limits["dependency_references"])
            self.assertLessEqual(pages+new_pages,limits["dependency_sources"])
            self.assertLessEqual(pages+new_pages+9+2,limits["presentation_files"])
            self._incremental_publication_profile(pages,new_pages,repeats,"near-ceiling",missing_repeats=10,compare_storage=True,adaptive_storage=True)
        self.assertEqual(cq.synthetic_capacity_limits()["profile"],"synthetic-default")

    def _incremental_publication_profile(self,pages,new_pages,repeats,profile,*,missing_repeats=None,compare_storage=False,adaptive_storage=False):
        if missing_repeats is None:
            missing_repeats = repeats
        self.assertGreaterEqual(missing_repeats,0)
        self.assertLessEqual(missing_repeats,repeats)
        # Retained single-archive build also sees the recoverable targets.
        self.assertLessEqual(pages*missing_repeats+pages//4,100000)
        import shutil
        import tarfile
        from io import BytesIO
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue_queries import (
            CatalogueQueries, CandidateLimit,
            extract_appended_archive_batch, build_append_candidate,
            reconstruct_append_candidate, seal_presentation_inventory,
            renew_dependency_store, seal_publication_stage, publish_sealed_stage)

        def write_tar(path,entries):
            with tarfile.open(path,"w:gz") as archive:
                for name,data in entries:
                    info=tarfile.TarInfo("example.com/site/"+name)
                    info.size=len(data)
                    archive.addfile(info,BytesIO(data))

        def tree(root):
            return {p.relative_to(root).as_posix():file_digest(p)
                    for p in root.rglob("*") if p.is_file()}

        def audits(directory):
            # Compare every typed row with an unambiguous length-delimited
            # digest rather than retaining both complete audit tables.
            from hashlib import sha256
            def typed(v):
                return {"blob":v.hex()} if isinstance(v,bytes) else v
            result={}
            with CatalogueQueries(directory) as q:
                for table,order in (("archives","seq"),("occurrences","id"),
                                    ("missing","id"),("affine","seq")):
                    h=sha256()
                    count=0
                    for row in q.db.execute(f"SELECT * FROM {table} ORDER BY {order}"):
                        data=json.dumps([typed(v) for v in row],ensure_ascii=True,
                            separators=(",",":"),allow_nan=False).encode("ascii")
                        h.update(len(data).to_bytes(8,"big"));h.update(data)
                        count+=1
                    result[table]=(count,h.hexdigest())
            return result

        def manifest_projection(path):
            from geocities_rebuild.catalogue import Stream,packed
            from hashlib import sha256
            digests={}
            counts={}
            metadata={}
            with path.open("r",encoding="ascii") as stream:
                for section,row in Stream(stream).entries():
                    if section=="metadata":
                        metadata[row[0]]=row[1]
                    else:
                        data=packed(row).encode("ascii")
                        h=digests.setdefault(section,sha256())
                        h.update(len(data).to_bytes(8,"big"));h.update(data)
                        counts[section]=counts.get(section,0)+1
            return metadata,{k:(counts[k],v.hexdigest()) for k,v in digests.items()}

        def footprint(root):
            files=logical=allocated=directories=directory_bytes=0
            from itertools import chain
            for p in chain((root,),root.rglob("*")):
                st=p.stat()
                if p.is_file():
                    files+=1;logical+=st.st_size;allocated+=st.st_blocks*512
                elif p.is_dir():
                    directories+=1;directory_bytes+=st.st_blocks*512
            return dict(files=files,logical_bytes=logical,allocated_file_bytes=allocated,
                        directories=directories,allocated_directory_bytes=directory_bytes,
                        allocated_total_bytes=allocated+directory_bytes,entries=files+directories)

        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            baseline=_filesystem_free(base)
            sources=base/"sources";sources.mkdir()
            a,b=sources/"a.tar.gz",sources/"b.tar.gz"
            retained=[("stable.gif",b"stable fixture")]
            for i in range(pages):
                data=(f'<html><p>page {i}</p>'+('<img src="stable.gif">'
                      '<img src="absent.gif">')*missing_repeats
                      +'<img src="stable.gif">'*(2*(repeats-missing_repeats))
                      +'<a href="#anchor">anchor</a>')
                if i%4==0:
                    data+=f'<img src="recover-{i//4%8}.gif">'
                retained.append((f"page-{i}.html",(data+"</html>").encode()))
            appended=[(f"recover-{i}.gif",f"asset {i}".encode()) for i in range(8)]
            appended += [(f"new-{i}.html",
                          f'<p>new {i}</p><img src="stable.gif"><img src="recover-{i%8}.gif">'.encode())
                         for i in range(new_pages)]
            write_tar(a,retained);write_tar(b,appended)
            ap,bp=file_digest(a),file_digest(b)
            from geocities_rebuild import catalogue_queries as cq
            timing={}
            inventory_scans={}
            filesystem_phases={}
            coexisting={}
            def timed(label,fn):
                # Sample the filesystem, not just named files. This can see
                # transient/unlinked scratch on the same device, but cannot
                # guarantee a peak between samples or isolate other writers.
                from threading import Thread,Event
                stop=Event()
                phase_start=_filesystem_free(base)
                minimum=[phase_start]
                errors=[]
                samples=[1]
                def sample():
                    while not stop.wait(0.1):
                        try:
                            minimum[0]=_filesystem_minimum([minimum[0],_filesystem_free(base)])
                            samples[0]+=1
                        except Exception as exc:
                            errors.append(exc)
                            return
                monitor=Thread(target=sample)
                monitor.start()
                start=perf_counter()
                try:
                    with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                        result=fn()
                    timing[label]=round(perf_counter()-start,6)
                    inventory_scans[label]=scan.call_count
                finally:
                    stop.set()
                    monitor.join()
                if errors:
                    raise errors[0]
                minimum[0]=_filesystem_minimum([minimum[0],_filesystem_free(base)])
                filesystem_phases[label]=dict(start_free=phase_start,minimum_free=minimum[0],samples=samples[0]+1,
                    consumed_during_phase=_filesystem_consumption(phase_start,minimum[0]),
                    consumed_from_empty_fixture=_filesystem_consumption(baseline,minimum[0]))
                return result

            old=base/"old";old_cat=base/"old-catalogue"
            old_dep=base/"old-dependencies";old_inv=base/"old-inventory"
            timed("retained_build",lambda:build(a,old,ap))
            old_report=timed("retained_catalogue",lambda:build_catalogue(old,old_cat))
            pins=dict(expected_manifest_sha256=file_digest(old/"manifest.json"),
                      expected_catalogue_sha256=old_report["database_sha256"])
            inv=timed("retained_inventory",lambda:seal_presentation_inventory(old,old_cat,old_inv,**pins))
            dep=timed("retained_dependencies",lambda:renew_dependency_store(old,old_cat,old_inv,old_dep,
                **dict(pins,expected_inventory_sha256=inv["inventory_sha256"])))
            coexisting["retained_ready"]=footprint(base)
            old_before=tree(old)
            old_cat_pin=file_digest(old_cat/"catalogue.sqlite3")
            old_dep_pin=file_digest(old_dep/"dependencies.sqlite3")

            def complete(stage,label):
                rec=stage/"reconstruction"
                final=timed(label+"_catalogue",lambda:build_catalogue(rec,stage/"catalogue"))
                binding=dict(expected_manifest_sha256=file_digest(rec/"manifest.json"),
                             expected_catalogue_sha256=final["database_sha256"])
                inventory=timed(label+"_inventory",lambda:seal_presentation_inventory(
                    rec,stage/"catalogue",stage/"inventory",**binding))
                binding["expected_inventory_sha256"]=inventory["inventory_sha256"]
                renewed=timed(label+"_renewal",lambda:renew_dependency_store(
                    rec,stage/"catalogue",stage/"inventory",stage/"dependencies",**binding))
                binding.update(expected_dependency_sha256=renewed["database_sha256"],
                               expected_summary_sha256=file_digest(rec/"summary.json"))
                seal=timed(label+"_seal",lambda:seal_publication_stage(stage,**binding))
                dest=base/(label+"-published")
                timed(label+"_publish",lambda:publish_sealed_stage(stage,dest,
                    **dict(binding,expected_publication_sha256=seal["publication_sha256"])))
                return dest,renewed

            clean=base/"clean-stage";clean.mkdir()
            timed("clean_build",lambda:build(a,clean/"reconstruction",ap,
                                            additional=b,additional_expected=bp))
            clean_published,clean_renewed=complete(clean,"clean")
            rec=clean_published/"reconstruction"
            expected_site=tree(rec/"site")
            expected_payloads=tree(rec/"payloads")
            expected_manifest=manifest_projection(rec/"manifest.json")
            expected_summary=json.loads((rec/"summary.json").read_text())
            expected_audits=audits(clean_published/"catalogue")
            clean_size=footprint(clean_published)
            coexisting["clean_published"]=footprint(base)
            shutil.rmtree(clean_published)
            incremental_baseline=_filesystem_free(base)

            stage=base/"incremental-stage";stage.mkdir()
            packet,candidate=base/"packet",base/"candidate"
            receipt=timed("incremental_extract",lambda:extract_appended_archive_batch(
                [(b,bp)],old_cat,packet,**pins))
            packet_pins=dict(pins,expected_packet_sha256=receipt["packet_sha256"])
            cand=timed("incremental_candidate",lambda:build_append_candidate(
                old_cat,packet,candidate,**packet_pins))
            coexisting["packet_and_candidate"]=footprint(base)
            integration_pins=dict(packet_pins,expected_candidate_sha256=cand["database_sha256"],
                expected_inventory_sha256=inv["inventory_sha256"],
                expected_dependency_sha256=dep["database_sha256"])
            def integrate(output):
                return reconstruct_append_candidate(old,old_cat,old_dep,old_inv,
                    packet,candidate,output,**integration_pins,return_audit_rows=False)

            # Explicit rejection before creating output when available scratch
            # or probe budget is insufficient. No claim of a hard disk quota.
            with patch("shutil.disk_usage",return_value=shutil._ntuple_diskusage(1,1,0)):
                with self.assertRaisesRegex(ValueError,"Insufficient integration scratch"):
                    integrate(base/"no-space")
            self.assertFalse((base/"no-space").exists())
            with patch("geocities_rebuild.catalogue_queries.MAX_PLAN_PROBES",1):
                with self.assertRaises(CandidateLimit):
                    integrate(base/"probe-limit")
            self.assertFalse((base/"probe-limit").exists())

            result=timed("incremental_build",lambda:integrate(stage/"reconstruction"))
            coexisting["integrated_stage"]=footprint(base)
            published,renewed=complete(stage,"incremental")
            coexisting["incremental_published"]=footprint(base)
            rec=published/"reconstruction"
            self.assertEqual(tree(rec/"site"),expected_site)
            self.assertEqual(tree(rec/"payloads"),expected_payloads)
            self.assertEqual(manifest_projection(rec/"manifest.json"),expected_manifest)
            self.assertEqual(json.loads((rec/"summary.json").read_text()),expected_summary)
            self.assertEqual(audits(published/"catalogue"),expected_audits)
            regenerated=pages//4
            expected_refs=pages*(2*repeats+1)+regenerated+2*new_pages
            self.assertEqual(result["members"],pages+1+8+new_pages)
            self.assertEqual(result["missing_count"],pages*missing_repeats)
            self.assertEqual(result["operations"],dict(regenerated_text=regenerated,copied_text=pages-regenerated,
                                copied_assets=1,new_assets=8,new_text=new_pages))
            self.assertEqual(renewed["references"],expected_refs)
            self.assertEqual(renewed["references"],clean_renewed["references"])
            if profile in ("expanded", "dense", "near-ceiling"):
                # Reopening under the preceding profile must refuse a genuinely
                # oversized store even with correct independent pins.
                preceding = "synthetic-default" if profile == "expanded" else "synthetic-expanded"
                with cq.synthetic_capacity_profile(preceding):
                    previous = cq.synthetic_capacity_limits()
                    with self.assertRaisesRegex(ValueError,"count or capacity profile"):
                        cq.DependencyQueries(published/"dependencies",
                            expected_manifest_sha256=file_digest(rec/"manifest.json"),
                            expected_database_sha256=renewed["database_sha256"])
                entries=sum(1 for p in published.rglob("*") if p.name!="publication.json")
                self.assertGreater(entries,previous["publication_entries"])
            for label in ("retained_dependencies","clean_inventory","clean_renewal","clean_seal","clean_publish",
                          "incremental_build","incremental_inventory","incremental_renewal",
                          "incremental_seal","incremental_publish"):
                self.assertEqual(inventory_scans[label],1,label)
            self.assertEqual(tree(old),old_before)
            self.assertEqual(file_digest(old_cat/"catalogue.sqlite3"),old_cat_pin)
            self.assertEqual(file_digest(old_dep/"dependencies.sqlite3"),old_dep_pin)
            self.assertEqual(file_digest(a),ap);self.assertEqual(file_digest(b),bp)
            # One warm-host observation only. No speed threshold or causal
            # performance claim. Existing source preparation is excluded
            # from the incremental total but reported separately.
            import resource
            dependency_path=published/"dependencies"/"dependencies.sqlite3"
            storage=_dependency_storage_observations(dependency_path)
            self.assertEqual(storage["references"],expected_refs)
            self.assertEqual(storage["sources"],pages+new_pages)
            self.assertEqual(storage["page_size"]*storage["page_count"],dependency_path.stat().st_size)
            self.assertLessEqual(storage["total_canonical_event_bytes"],cq.MAX_DEPENDENCY_INPUT)
            self.assertLessEqual(storage["max_event_bytes"],cq.MAX_DEPENDENCY_EVENT)
            self.assertGreater(storage["probe_postings"],0)
            # These fixtures have ten simple ASCII asset targets; each has
            # five exact and three folded keys. Local fragments have none.
            self.assertEqual(storage["probe_postings"],8*(expected_refs-pages))
            self.assertEqual(storage["distinct_probe_keys"],80)
            self.assertLessEqual(storage["distinct_probe_keys"],storage["probe_postings"])
            self.assertLessEqual(storage["distinct_probe_host_and_path_bytes"],
                                 storage["probe_host_and_path_bytes"])
            if storage["object_pages"] is not None:
                self.assertGreaterEqual(storage["unattributed_page_bytes"],0)
                self.assertEqual(sum(o["allocated_bytes"] for o in storage["object_pages"].values())
                                 +storage["unattributed_page_bytes"],dependency_path.stat().st_size)
            report=dict(profile=profile,sqlite_version=sqlite3.sqlite_version,
                dependency_storage=storage,
                capacity_limits=cq.synthetic_capacity_limits(),
                filesystem=dict(baseline_free=baseline,incremental_baseline_free=incremental_baseline,
                    incremental_sampled_peak_consumption=_filesystem_consumption(incremental_baseline,
                        _filesystem_minimum([v["minimum_free"] for k,v in filesystem_phases.items()
                                             if k.startswith("incremental_")])),
                    phase_samples=filesystem_phases,
                    sampled_peak_consumption=_filesystem_consumption(baseline,
                        _filesystem_minimum([v["minimum_free"] for v in filesystem_phases.values()])),
                    coexisting_named_footprints=coexisting,
                    sample_interval_seconds=0.1,
                    caveat="filesystem-wide sampled delta; not isolated, not a hard peak or quota"),
                known_integration_allowances=dict(
                    append_packet_bytes=cq.MAX_APPEND_PAYLOAD_BYTES+cq.MAX_APPEND_PACKET_BYTES,
                    candidate_main_db_bytes=cq.MAX_CANDIDATE_DATABASE,
                    integration_stage_and_spools_bytes=cq.integration_scratch_bytes()),
                tracked_incremental_logical_allowances=_tracked_incremental_allowances(),
                retained_members=pages+1,appended_members=8+new_pages,
                final_members=pages+1+8+new_pages,
                reference_observations=renewed["references"],missing=result["missing_count"],
                operations=result["operations"],seconds=timing,inventory_scans=inventory_scans,
                clean_total_seconds=round(sum(v for k,v in timing.items() if k.startswith("clean_")),6),
                incremental_total_seconds=round(sum(v for k,v in timing.items() if k.startswith("incremental_")),6),
                retained_preparation_seconds=round(sum(v for k,v in timing.items() if k.startswith("retained_")),6),
                clean_published_footprint=clean_size,incremental_published_footprint=footprint(published),
                packet_footprint=footprint(packet),candidate_footprint=footprint(candidate),
                publication_receipt_bytes=(published/"publication.json").stat().st_size,
                manifest_bytes=(rec/"manifest.json").stat().st_size,
                inventory_bytes=(published/"inventory"/"inventory.json").stat().st_size,
                dependency_database_bytes=(published/"dependencies"/"dependencies.sqlite3").stat().st_size,
                missing_report_bytes=(rec/"site"/"missing.html").stat().st_size,
                directory_report_bytes=(rec/"site"/"index.html").stat().st_size,
                catalogue_database_bytes=(published/"catalogue"/"catalogue.sqlite3").stat().st_size,
                process_lifetime_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            print("INCREMENTAL_PUBLICATION_SCALE "+json.dumps(dict(report,source_spool="disk-backed"),sort_keys=True),flush=True)
            if compare_storage:
                self._compare_dependency_storage(base,published,profile,adaptive_storage)

    def test_dependency_storage_distributions(self):
        """Bounded, matched-length missing-target workload; not native distribution."""
        import tarfile
        from io import BytesIO
        from geocities_rebuild.international_pilot import build
        from geocities_rebuild.catalogue_queries import seal_presentation_inventory
        pages, per_page, shared_keys = 256, 8, 16
        references=pages*per_page
        for distribution in ("sparse","mixed","dense"):
            with self.subTest(distribution=distribution), tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp)
                source=base/"source";source.mkdir()
                archive=source/"source.tar.gz"
                # Fixed-width ASCII targets and equal HTML reference counts;
                # only key reuse changes. All targets intentionally absent.
                with tarfile.open(archive,"w:gz") as tar:
                    for page in range(pages):
                        targets=[]
                        for index in range(per_page):
                            ordinal=page*per_page+index
                            if distribution=="sparse" or (distribution=="mixed" and ordinal%2==0):
                                key=shared_keys+ordinal
                            else:
                                key=(ordinal//2 if distribution=="mixed" else ordinal)%shared_keys
                            targets.append(f'<img src="target-{key:06d}.gif">')
                        data=(f'<html><p>page {page:06d}</p>'+"".join(targets)+"</html>").encode("ascii")
                        info=tarfile.TarInfo(f"example.com/site/page-{page:06d}.html")
                        info.size=len(data)
                        tar.addfile(info,BytesIO(data))
                archive_pin=file_digest(archive)
                stage=base/"pinned";stage.mkdir()
                rec=stage/"reconstruction"
                build(archive,rec,archive_pin)
                cat=build_catalogue(rec,stage/"catalogue")
                seal_presentation_inventory(rec,stage/"catalogue",stage/"inventory",
                    expected_manifest_sha256=file_digest(rec/"manifest.json"),
                    expected_catalogue_sha256=cat["database_sha256"])
                pairs=self._compare_dependency_storage(base,stage,"distribution-"+distribution,True)
                # Each ordinary ASCII asset URL generates eight distinct
                # exact/folded resolver keys. No fragments or captured targets.
                direct_refs=references if distribution=="sparse" else references//2 if distribution=="mixed" else 0
                repeated_keys=0 if distribution=="sparse" else shared_keys
                expected_partition=dict(direct_probes=8*direct_refs,probe_keys=8*repeated_keys,
                                        shared_probes=8*(references-direct_refs))
                for pair in pairs:
                    verified=pair["verification"]
                    self.assertEqual(verified["sources"],pages)
                    self.assertEqual(verified["references"],references)
                    self.assertEqual(verified["missing"],references)
                    self.assertEqual(verified["probes"],8*references)
                self.assertEqual(pairs[2]["probe_partition"],expected_partition)
                self.assertEqual(file_digest(archive),archive_pin)

    def _compare_dependency_storage(self,base,published,profile,adaptive_storage):
        """Renew from the same independently pinned corpus; compare logical parity."""
        import shutil
        from geocities_rebuild import catalogue_queries as cq
        from geocities_rebuild.catalogue_queries import renew_dependency_store
        rec=published/"reconstruction"
        def tree(root):
            return {p.relative_to(root).as_posix():file_digest(p)
                    for p in root.rglob("*") if p.is_file()}
        # All compared versions renew from the very same pinned corpus.
        from hashlib import sha256
        from geocities_rebuild.catalogue import packed
        binding=dict(expected_manifest_sha256=file_digest(rec/"manifest.json"),
                     expected_catalogue_sha256=file_digest(published/"catalogue"/"catalogue.sqlite3"),
                     expected_inventory_sha256=file_digest(published/"inventory"/"inventory.json"))
        # Inventory seal pin is its actual file digest; no receipt-derived trust.
        before=tree(published)
        pairs=[]
        pair_baseline=_filesystem_free(base)
        for version in ((1,2,3) if adaptive_storage else (1,2)):
            out=base/("paired-dependencies-"+str(version))
            # Observe filesystem-wide free space while renewal runs.
            # Keep only running minima and a sample count; this is
            # not a hard peak, a quota, or process-exclusive usage.
            from threading import Event, Thread
            stop=Event()
            start_sample=_filesystem_free(base)
            samples=[start_sample]
            sample_count=[1]
            sample_errors=[]
            def observe():
                while not stop.wait(0.25):
                    try:
                        samples[0]=_filesystem_minimum((samples[0],_filesystem_free(base)))
                        sample_count[0]+=1
                    except OSError as exc:
                        sample_errors.append(str(exc))
                        return
            sampler=Thread(target=observe)
            start=perf_counter()
            sampler.start()
            try:
                receipt=renew_dependency_store(rec,published/"catalogue",published/"inventory",
                    out,storage_version=version,**binding)
            finally:
                stop.set()
                sampler.join()
            final_sample=_filesystem_free(base)
            minimum=_filesystem_minimum((samples[0],final_sample))
            self.assertFalse(sample_errors)
            renewal_sample=_filesystem_consumption(pair_baseline,final_sample)
            renewal_sampled_max=_filesystem_consumption(start_sample,minimum)
            renewal_seconds=perf_counter()-start
            start=perf_counter()
            with cq.DependencyQueries(out,
                    expected_manifest_sha256=binding["expected_manifest_sha256"],
                    expected_catalogue_sha256=binding["expected_catalogue_sha256"],
                    expected_database_sha256=receipt["database_sha256"]) as reader:
                open_seconds=perf_counter()-start
                start=perf_counter()
                def digest(rows):
                    h=sha256()
                    for row in rows:
                        data=packed(list(row)).encode("ascii")
                        h.update(len(data).to_bytes(8,"big"));h.update(data)
                    return h.hexdigest()
                reference_digest=digest(reader.reference_rows())
                reference_seconds=perf_counter()-start
                start=perf_counter()
                probe_digest=digest((mode,host,path.hex(),ref_id) for mode,host,path,ref_id
                    in reader.db.execute("SELECT mode,host,path,ref_id FROM probes ORDER BY mode,host,path,ref_id"))
                probe_seconds=perf_counter()-start
                partition=None
                if version==3:
                    partition={table:reader.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                               for table in ("direct_probes","probe_keys","shared_probes")}
                    self.assertEqual(partition["direct_probes"]+partition["shared_probes"],reader.probe_count())
                self.assertEqual(reader.storage_version,version)
                start=perf_counter()
                self.assertIsNone(reader.db.execute("PRAGMA foreign_key_check").fetchone())
                foreign_key_seconds=perf_counter()-start
                page_observations=_sqlite_page_observations(reader.db)
                self.assertEqual(page_observations["page_size"]*page_observations["page_count"],
                                 receipt["database_bytes"])
                self.assertLessEqual(page_observations["freelist_count"],page_observations["page_count"])
                object_pages=page_observations["object_pages"]
                objects=None
                if object_pages is not None:
                    objects={name:o["allocated_bytes"] for name,o in object_pages.items()}
                    for o in object_pages.values():
                        self.assertEqual(o["pages"]*page_observations["page_size"],o["allocated_bytes"])
                        self.assertGreaterEqual(o["payload_bytes"],0)
                        self.assertGreaterEqual(o["unused_bytes"],0)
                        self.assertLessEqual(o["payload_bytes"]+o["unused_bytes"],o["allocated_bytes"])
                    self.assertGreaterEqual(page_observations["other_page_bytes"],0)
                    self.assertEqual(sum(objects.values())+page_observations["freelist_bytes"]
                                     +page_observations["other_page_bytes"],receipt["database_bytes"])
            database=out/"dependencies.sqlite3"
            self.assertEqual(file_digest(database),receipt["database_sha256"])
            self.assertEqual(database.stat().st_size,receipt["database_bytes"])
            allocated_bytes=database.stat().st_blocks*512
            pairs.append(dict(version=version,bytes=receipt["database_bytes"],
                allocated_file_bytes=allocated_bytes,
                object_bytes=objects,**page_observations,
                foreign_key_seconds=foreign_key_seconds,renewal_sample=renewal_sample,
                renewal_sampled_max=renewal_sampled_max,renewal_sample_count=sample_count[0]+1,
                renewal_available_start=start_sample,renewal_available_minimum=minimum,
                renewal_seconds=renewal_seconds,open_seconds=open_seconds,
                reference_seconds=reference_seconds,reference_digest=reference_digest,
                probe_seconds=probe_seconds,probe_partition=partition,
                probe_digest=probe_digest,verification=receipt["verification"]))
            shutil.rmtree(out)
        for key in ("reference_digest","probe_digest","verification"):
            for compared in pairs[1:]:
                self.assertEqual(pairs[0][key],compared[key])
        self.assertEqual(tree(published),before)
        print("DEPENDENCY_STORAGE_PAIR "+json.dumps(dict(profile=profile,versions=pairs,
            caveat="sequential ascending versions; warm-cache and host effects uncontrolled; 250 ms filesystem-wide samples plus start/end are not a hard peak or quota; FK pass timed separately after open, not subtraction of verified open cost"),sort_keys=True),flush=True)
        return pairs
