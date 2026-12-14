"""Pinned synthetic candidate discovery; never select, recover or fetch bytes."""
from dataclasses import asdict, dataclass
from storage_comparison_trial import canonical, sha
from storage_manifest_trial import ManifestTrial, bounded
from storage_url_resolution_trial import lookup_key
from storage_resource_time_trial import stamp
from storage_payload_assessment_trial import assess, VERSION as ASSESSMENT_VERSION

VERSION="synthetic-candidate-registry-v1"
ROLES=("original","historical-comparison","external-mirror","archived-recovery")
COVERAGE={"indexed-scope","partial","not-indexed","unknown"}
MAX_COLLECTIONS=16
MAX_CLAIMS=192


@dataclass(frozen=True)
class Collection:
    name: str
    role: str
    evidence: str


@dataclass(frozen=True)
class Coverage:
    collection: str
    target_url: str
    state: str
    evidence: str


@dataclass(frozen=True)
class Mapping:
    ordinal: int
    target_url: str
    evidence: str


class Registry:
    def __init__(self,trial,parent_pin,collections,coverage=(),mappings=()):
        if type(trial) is not ManifestTrial:
            raise ValueError("Pinned synthetic trial required")
        trial.verify(trial.manifest(),parent_pin)
        if not 1<=len(collections)<=MAX_COLLECTIONS or len(coverage)>MAX_CLAIMS or len(mappings)>MAX_CLAIMS:
            raise ValueError("Registry claim cap")
        self.trial=trial
        self.parent_pin=parent_pin
        self.collections={}
        self.coverage={}
        self.mappings={}
        for c in collections:
            if type(c) is not Collection or c.name in self.collections or c.role not in ROLES:
                raise ValueError("Invalid collection role claim")
            bounded(c.name,"synthetic:")
            bounded(c.evidence,"synthetic:role:")
            self.collections[c.name]=c
        if not {s.collection for s in trial.sources.values()}<=self.collections.keys():
            raise ValueError("Missing source role")
        for c in coverage:
            if type(c) is not Coverage or c.collection not in self.collections or c.state not in COVERAGE:
                raise ValueError("Invalid coverage claim")
            key=(c.collection,lookup_key(c.target_url))
            if key in self.coverage:
                raise ValueError("Conflicting or duplicate coverage")
            bounded(c.evidence,"synthetic:coverage:")
            self.coverage[key]=c
        for m in mappings:
            if type(m) is not Mapping or type(m.ordinal) is not int or m.ordinal not in trial.index.rows:
                raise ValueError("Invalid mapped occurrence")
            key=(m.ordinal,lookup_key(m.target_url))
            if key in self.mappings:
                raise ValueError("Duplicate mapping")
            source=trial.sources[m.ordinal]
            if self.collections[source.collection].role=="original":
                raise ValueError("Original URL aliases not approved here")
            if lookup_key(trial.index.rows[m.ordinal].url)==key[1]:
                raise ValueError("Redundant exact mapping")
            bounded(m.evidence,"synthetic:mapping:")
            self.mappings[key]=m

    def manifest(self):
        self.trial.verify(self.trial.manifest(),self.parent_pin)
        return canonical(dict(schema=VERSION,parent_sha256=self.parent_pin,
            assessment_version=ASSESSMENT_VERSION,
            collections=[asdict(c) for _,c in sorted(self.collections.items())],
            coverage=[asdict(c) for _,c in sorted(self.coverage.items())],
            mappings=[asdict(m) for _,m in sorted(self.mappings.items())]))

    def verify(self,data,expected_pin):
        if type(data) is not bytes or sha(data)!=expected_pin or data!=self.manifest():
            raise ValueError("Registry pin or canonical identity mismatch")

    def discover(self,registry_pin,target_url,expected_kind,*,quarantine=None):
        self.verify(self.manifest(),registry_pin)
        key=lookup_key(target_url)
        if quarantine is None:
            quarantine={}
        if type(quarantine) is not dict or any(type(i) is not int or i not in self.trial.index.rows for i in quarantine):
            raise ValueError("Invalid quarantine claims")
        for v in quarantine.values():
            bounded(v,"synthetic:quarantine:")
        exact=set(self.trial.index.keys.get(key,()))
        mapped={i:m for (i,k),m in self.mappings.items() if k==key}
        found=exact|mapped.keys()
        if set(quarantine)-found:
            raise ValueError("Quarantine claim outside candidate universe")
        records=[]
        for i in sorted(found):
            r=self.trial.index.rows[i]
            s=self.trial.sources[i]
            c=self.collections[s.collection]
            state,bounds=r.chronology()
            cohort,cohort_key=s.cohort()
            records.append(dict(ordinal=i,collection=s.collection,role=c.role,
                source_archive=s.archive,source_sha256=s.source_sha256,member_ordinal=s.member_ordinal,
                source_locator=s.locator,source_url=r.url,raw_name_hex=r.raw_name_hex,
                payload_sha256=r.digest,chronology=state,
                capture_bounds=[stamp(v) if v else None for v in bounds] if bounds else None,
                cohort_state=cohort,cohort_key=cohort_key,
                match="exact" if i in exact else "explicit-mapping",
                mapping=asdict(mapped[i]) if i in mapped else None,
                assessment=asdict(assess(self.trial,self.parent_pin,i,expected_kind,
                                        quarantine_evidence=quarantine.get(i)))))
        # Candidate ordering is stable by ordinal; discovery tiers are metadata,
        # never selection priority. Preserve every same-byte and conflicting record.
        discovery_order=sorted(found,key=lambda i:(ROLES.index(
            self.collections[self.trial.sources[i].collection].role),i))
        scopes=[]
        for name in sorted(self.collections):
            claim=self.coverage.get((name,key))
            ids=tuple(r["ordinal"] for r in records if r["collection"]==name)
            state=claim.state if claim else "unknown"
            absence=("candidates-present" if ids else
                     "no-known-capture" if state=="indexed-scope" else
                     "not-yet-indexed" if state in ("partial","not-indexed") else "coverage-unknown")
            scopes.append(dict(collection=name,coverage=asdict(claim) if claim else None,
                               candidate_ordinals=ids,absence=absence))
        return dict(schema=VERSION,registry_sha256=registry_pin,parent_sha256=self.parent_pin,
                    target_url=target_url,expected_kind=expected_kind,candidates=records,
                    discovery_order=discovery_order,coverage=scopes,selected=None)
