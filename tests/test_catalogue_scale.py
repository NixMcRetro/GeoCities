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


class CatalogueScaleTest(unittest.TestCase):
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
        self._incremental_publication_profile(4096,64,3,"larger")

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

    def _incremental_publication_profile(self,pages,new_pages,repeats,profile):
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
            files=logical=allocated=0
            for p in root.rglob("*"):
                if p.is_file():
                    st=p.stat();files+=1;logical+=st.st_size;allocated+=st.st_blocks*512
            return dict(files=files,logical_bytes=logical,allocated_file_bytes=allocated)

        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            sources=base/"sources";sources.mkdir()
            a,b=sources/"a.tar.gz",sources/"b.tar.gz"
            retained=[("stable.gif",b"stable fixture")]
            for i in range(pages):
                data=(f'<html><p>page {i}</p>'+('<img src="stable.gif">'
                      '<img src="absent.gif">')*repeats+'<a href="#anchor">anchor</a>')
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
            def timed(label,fn):
                start=perf_counter()
                with patch.object(cq,"_presentation_snapshot",wraps=cq._presentation_snapshot) as scan:
                    result=fn()
                timing[label]=round(perf_counter()-start,6)
                inventory_scans[label]=scan.call_count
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
            shutil.rmtree(clean_published)

            stage=base/"incremental-stage";stage.mkdir()
            packet,candidate=base/"packet",base/"candidate"
            receipt=timed("incremental_extract",lambda:extract_appended_archive_batch(
                [(b,bp)],old_cat,packet,**pins))
            packet_pins=dict(pins,expected_packet_sha256=receipt["packet_sha256"])
            cand=timed("incremental_candidate",lambda:build_append_candidate(
                old_cat,packet,candidate,**packet_pins))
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
            published,renewed=complete(stage,"incremental")
            rec=published/"reconstruction"
            self.assertEqual(tree(rec/"site"),expected_site)
            self.assertEqual(tree(rec/"payloads"),expected_payloads)
            self.assertEqual(manifest_projection(rec/"manifest.json"),expected_manifest)
            self.assertEqual(json.loads((rec/"summary.json").read_text()),expected_summary)
            self.assertEqual(audits(published/"catalogue"),expected_audits)
            regenerated=pages//4
            expected_refs=pages*(2*repeats+1)+regenerated+2*new_pages
            self.assertEqual(result["members"],pages+1+8+new_pages)
            self.assertEqual(result["missing_count"],pages*repeats)
            self.assertEqual(result["operations"],dict(regenerated_text=regenerated,copied_text=pages-regenerated,
                                copied_assets=1,new_assets=8,new_text=new_pages))
            self.assertEqual(renewed["references"],expected_refs)
            self.assertEqual(renewed["references"],clean_renewed["references"])
            if profile == "expanded":
                # Reopening under the ordinary profile must refuse a genuinely
                # oversized store even with correct independent pins.
                with cq.synthetic_capacity_profile("synthetic-default"):
                    with self.assertRaisesRegex(ValueError,"count or capacity profile"):
                        cq.DependencyQueries(published/"dependencies",
                            expected_manifest_sha256=file_digest(rec/"manifest.json"),
                            expected_database_sha256=renewed["database_sha256"])
                entries=sum(1 for p in published.rglob("*") if p.name!="publication.json")
                self.assertGreater(entries,cq.MAX_PUBLICATION_FILES)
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
            report=dict(profile=profile,sqlite_version=sqlite3.sqlite_version,
                capacity_limits=cq.synthetic_capacity_limits(),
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
                catalogue_database_bytes=(published/"catalogue"/"catalogue.sqlite3").stat().st_size,
                process_lifetime_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            print("INCREMENTAL_PUBLICATION_SCALE "+json.dumps(dict(report,source_spool="disk-backed"),sort_keys=True),flush=True)

