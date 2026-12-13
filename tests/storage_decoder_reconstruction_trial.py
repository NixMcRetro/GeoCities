"""Fixed synthetic publication-to-reconstruction bridge, not archive replay."""
from dataclasses import replace
import json

from storage_comparison_trial import canonical,sha
from storage_decoder_publication_trial import inspect,derive,bounded_read,MAX_IPC
from storage_capture_time_trial import Evidence
from storage_manifest_trial import ManifestTrial,CohortClaim
from storage_resource_time_trial import Response
from storage_candidate_registry_trial import Registry,Collection
from test_sevenzip_decoder_trial import RECON_NAMES,RECON_PAYLOADS

MODE="reconstruction"
ROOT="http://synthetic.invalid/Area/1234/"
AT="2001-06-01T12:00:00Z"


PROFILES=("complete","missing","unknown-capture","unknown-response","conflict")


def fixture_claims(pins,profile="complete"):
    """Fixed independent test oracle, not actual historical facts.

    The trusted caller selects the expected evidence profile, never the
    candidate. Complete profile retains its original canonical v1 bytes.
    """
    if type(profile) is not str or profile not in PROFILES:
        raise ValueError("Unknown independent evidence profile")
    records=[dict(ordinal=i,raw_name_hex=n.encode("utf-16le").hex(),
        payload_sha256=sha(p),url=ROOT+n,capture=AT,status=200,
        locator="synthetic:fixture-capture:"+str(i))
        for i,(n,p) in enumerate(zip(RECON_NAMES,RECON_PAYLOADS))]
    result=dict(schema="synthetic-decoder-capture-claims-v1",
        archive_sha256=pins[0],source_manifest_sha256=pins[1],records=records)
    if profile!="complete":
        result.update(schema="synthetic-decoder-capture-claims-v2",profile=profile)
        if profile=="missing":
            records.pop(2)  # No URL, time, response or cohort claim for member 2.
        elif profile=="unknown-capture":
            records[2].update(capture=None,status=None)
        elif profile=="unknown-response":
            records[2].update(status=None)
        elif profile=="conflict":
            records[2].update(second_capture="2001-06-01T12:01:00Z",
                second_locator="synthetic:fixture-conflicting-capture:2")
    return canonical(result)


def reopen(root,backend,pins,*,publication_pin,claims,claims_pin,profile="complete"):
    # Parent-known expected bytes, not candidate-supplied evidence.
    if (type(claims) is not bytes or len(claims)>8192 or sha(claims)!=claims_pin
            or claims!=fixture_claims(pins,profile)):
        raise ValueError("Independent capture claims mismatch")
    published=inspect(root,backend,MODE,pins)
    if published is None or sha(canonical(published))!=publication_pin:
        raise ValueError("Independent publication pin mismatch")
    attempt=root/published["attempt"]
    ipc=bounded_read(attempt/"decoder.json",MAX_IPC)
    diagnostic=bounded_read(attempt/"diagnostic",MAX_IPC)
    status=json.loads(bounded_read(attempt/"status.json",1024))
    if sha(ipc)!=published["ipc_sha256"]:
        raise ValueError("Published IPC changed")
    actual,_,storage_pin,receipt=derive(MODE,pins,ipc,diagnostic,status,
                                      published["resource_budget_sha256"])
    actual.verify(actual.manifest(),storage_pin)
    if (sha(receipt)!=published["receipt_sha256"]
            or storage_pin!=published["storage"]["manifest_sha256"]):
        raise ValueError("Publication receipt mismatch")
    rows=[]; responses=[]; sources=[]
    by_ordinal={c["ordinal"]:c for c in json.loads(claims)["records"]}
    # Iterate decoded occurrences, not claims: absence is not permission to
    # drop payloads or derive a historical URL from an archive member name.
    for i,row in sorted(actual.index.rows.items()):
        c=by_ordinal.get(i)
        cohorts=()
        locator="synthetic:publication:"+publication_pin+":claims:"+claims_pin+":member:"+str(i)
        if c is None:
            rows.append(row)  # Keep the original synthetic member locator URL.
            responses.append(actual.resource.responses[i])
            locator+=":unmapped"
        else:
            if row.raw_name_hex!=c["raw_name_hex"] or row.digest!=c["payload_sha256"]:
                raise ValueError("Claim occurrence mismatch")
            evidence=()
            if c["capture"] is not None:
                evidence=(Evidence("capture",c["capture"],
                    "synthetic:independent-fixture-capture",c["locator"],"second"),)
                cohorts=(CohortClaim("synthetic:fixture-crawl","fixed-crawl",c["locator"],
                                     "explicit synthetic same-crawl fixture"),)
            if "second_capture" in c:
                evidence+=(Evidence("capture",c["second_capture"],
                    "synthetic:independent-conflicting-fixture",c["second_locator"],"second"),)
                cohorts+=(CohortClaim("synthetic:fixture-crawl","conflicting-crawl",
                    c["second_locator"],"explicit contradictory synthetic fixture"),)
            rows.append(replace(row,url=c["url"],evidence=evidence))
            responses.append(Response(i,c["status"]))
        sources.append(replace(actual.sources[i],locator=locator,cohorts=cohorts))
    trial=ManifestTrial(rows,responses,sources)
    if inspect(root,backend,MODE,pins)!=published:
        raise ValueError("Publication changed during reconstruction import")
    return Registry(trial,sha(trial.manifest()),(Collection("synthetic:decoder-fixtures",
        "original","synthetic:role:fixed-reconstruction-fixture"),))
