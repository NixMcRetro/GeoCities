"""Explicit bounded nested archive inventory; synthetic fixtures only."""
import hashlib
import io
import json

from .source_inventory import raw_key
from .source_manifest import parse_manifest, _id
from .tar_stream import _inventory_ustar, _limit, MAX_STREAM, MAX_MEMBERS
from .compressed_tar import _inventory_compressed_ustar
from .zip_stream import _inventory_zip, MAX_METADATA

SUFFIX = {"tar":"tar", "zip":"zip", "tar-gz":"tar.gz",
          "tar-bz2":"tar.bz2", "tar-xz":"tar.xz"}
MAX_DEPTH = 4
MAX_ARCHIVES = 64
MAX_CAPTURE = 16*1024*1024


class _Capture:
    def __init__(self, selected, remaining, member_cap):
        self.selected = selected
        self.remaining = remaining
        self.member_cap = member_cap
        self.reserved = 0
        self.buffers = {}

    def begin(self, ordinal, size, directory):
        if ordinal not in self.selected:
            return None
        if directory or size > self.member_cap or size > self.remaining-self.reserved:
            raise ValueError("Selected nested member invalid or capture budget exceeded")
        self.reserved += size
        target = bytearray()
        self.buffers[ordinal] = target
        return target


def _derived_manifest(role, collection, parent_sha, member, fmt):
    # Internal parser binding, NOT an independent publisher claim.
    return json.dumps({"version":1, "dataset_role":role, "collection_id":collection,
        "evidence":[{"id":"parent","kind":"local-observation","sha256":parent_sha}],
        "archives":[{"id":"nested","format":fmt,"evidence_id":"parent",
        "expected_count":1,"volumes":[{"path_b64":raw_key(("member."+SUFFIX[fmt]).encode()),
        "ordinal":0,"size":member["size"],"sha256":member["sha256"],
        "md5":None,"evidence_id":"parent"}]}]}, sort_keys=True,
        separators=(",",":")).encode()


def inventory_nested(manifest, stream, *, manifest_sha256, archive_id, selections,
                     max_depth=MAX_DEPTH, max_archives=MAX_ARCHIVES,
                     max_input_bytes=MAX_STREAM, max_expanded_bytes=MAX_STREAM,
                     max_members=MAX_MEMBERS, max_member_bytes=8*1024*1024,
                     max_capture_bytes=MAX_CAPTURE, max_zip_metadata_bytes=MAX_METADATA):
    """Inventory a root and explicitly chosen descendant member occurrences.

    selections maps ordinal tuples (relative to root) to explicit formats.
    No suffix guessing, discovery, implicit recursion or arbitrary callbacks.
    Parent must pass entire archive verification before any child is parsed.
    Limits are cumulative across all nodes, including repeated occurrences.
    Returns no payload bytes or partial tree; restarts at root after failure.
    """
    _limit(max_depth, MAX_DEPTH)
    _limit(max_archives, MAX_ARCHIVES, 1)
    _limit(max_input_bytes, MAX_STREAM, 1)
    _limit(max_expanded_bytes, MAX_STREAM)
    _limit(max_members, MAX_MEMBERS)
    _limit(max_member_bytes, MAX_STREAM)
    _limit(max_capture_bytes, MAX_CAPTURE)
    _limit(max_zip_metadata_bytes, MAX_METADATA)
    _id(archive_id)
    if type(selections) is not dict or len(selections)+1 > max_archives:
        raise ValueError("Invalid nested selection count")
    for key, fmt in selections.items():
        if (type(key) is not tuple or not 1<=len(key)<=max_depth or
                any(type(i) is not int or not 0<=i<MAX_MEMBERS for i in key) or
                not isinstance(fmt,str) or fmt not in SUFFIX or
                (len(key)>1 and key[:-1] not in selections)):
            raise ValueError("Invalid nested selection or missing ancestor")
    plan = dict(selections)
    children = {}
    for key, fmt in plan.items():
        children.setdefault(key[:-1],{})[key[-1]] = fmt
    parsed = parse_manifest(manifest)
    if parsed["manifest_sha256"] != manifest_sha256:
        raise ValueError("Manifest pin mismatch")
    root = next((a for a in parsed["claims"]["archives"] if a["id"]==archive_id),None)
    if root is None or root["format"] not in SUFFIX:
        raise ValueError("Unsupported root archive")
    role, collection = parsed["claims"]["dataset_role"], parsed["claims"]["collection_id"]
    used = {"input_bytes":0,"expanded_bytes":0,"members":0,"capture_bytes":0,
            "zip_metadata_bytes":0,"archives":0}
    nodes = []

    def visit(data, source, ident, fmt, key, lineage, input_size):
        if input_size > max_input_bytes-used["input_bytes"]:
            raise ValueError("Cumulative archive input budget exceeded")
        used["input_bytes"] += input_size
        used["archives"] += 1
        # Leaf readers currently require a positive member limit, even for
        # empty archives. At zero remaining, conservatively refuse the node.
        remaining_members = max_members-used["members"]
        expanded = max_expanded_bytes-used["expanded_bytes"]
        selected = children.get(key,{})
        capture = _Capture(selected, max_capture_bytes-used["capture_bytes"], max_member_bytes)
        common = dict(manifest_sha256=hashlib.sha256(data).hexdigest(),
                      archive_id=ident, max_members=remaining_members,
                      max_member_bytes=max_member_bytes, max_payload_bytes=expanded,
                      capture=capture)
        if fmt == "zip":
            result = _inventory_zip(data,source,max_archive_bytes=input_size,
                     max_metadata_bytes=max_zip_metadata_bytes-used["zip_metadata_bytes"],**common)
            expansion = result["payload_bytes"]
            used["zip_metadata_bytes"] += result["metadata_bytes"]
        elif fmt == "tar":
            result = _inventory_ustar(data,source,max_stream_bytes=min(input_size,expanded),**common)
            expansion = result["stream_bytes"]
        else:
            result = _inventory_compressed_ustar(data,source,max_compressed_bytes=input_size,
                     max_expanded_bytes=expanded,**common)
            expansion = result["expanded_bytes"]
        used["expanded_bytes"] += expansion
        used["members"] += result["member_count"]
        used["capture_bytes"] += capture.reserved
        if set(capture.buffers) != set(selected):
            raise ValueError("Selected nested occurrence absent")
        result["fixity_basis"] = "parent_member_observation" if key else "root_expected_manifest"
        if key:
            result["derived_manifest_sha256"] = result.pop("manifest_sha256")
            result["derived_parser_archive_id"] = result.pop("archive_id")
            result["derived_parser_placeholder_path_b64"] = result.pop("volume_path_b64")
        nodes.append({"ordinal_path":list(key), "lineage":lineage, "inventory":result})
        for ordinal, child_fmt in sorted(selected.items()):
            row = result["members"][ordinal]
            buf = capture.buffers.pop(ordinal)
            if len(buf)!=row["size"] or hashlib.sha256(buf).hexdigest()!=row["sha256"]:
                raise ValueError("Nested capture does not match parent member")
            child_data = _derived_manifest(role,collection,result["archive_sha256"],row,child_fmt)
            edge = {"parent_archive_sha256":result["archive_sha256"],
                    "member_ordinal":ordinal,"path_b64":row["path_b64"],
                    "member_sha256":row["sha256"],"size":row["size"]}
            visit(child_data,io.BytesIO(buf),"nested",child_fmt,key+(ordinal,),
                  lineage+[edge],len(buf))

    visit(manifest,stream,archive_id,root["format"],(),[],root["volumes"][0]["size"])
    return {"version":1,"root_manifest_sha256":manifest_sha256,"root_archive_id":archive_id,
            "collection_id":collection,"dataset_role":role,"usage":used,
            "selections":[{"ordinal_path":list(k),"format":v} for k,v in sorted(plan.items())],
            "nodes":nodes,"provenance_verified":False,"extracted":False}
