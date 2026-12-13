"""Parent-side verification of tiny synthetic decoder IPC, not production ingest."""
import hashlib
import json
import math
import re
import zlib

MAX_IPC = 65536
MAX_OUTPUT = 1024
POSITIVE = {"reconstruction","solid","non-solid","multipart","disk-multipart","encoded",
            "external-solid","external-non-solid","external-multipart",
            "external-encoded","external-empty"}
REJECTED = {"external-encrypted","external-unsupported"}


def require(condition):
    if not condition:
        raise ValueError("Invalid or unbound synthetic decoder result")


def unique(pairs):
    result = {}
    for key,value in pairs:
        require(key not in result)
        result[key]=value
    return result


def constant(_):
    raise ValueError("Nonfinite JSON constant")


def integer(value,maximum):
    return type(value) is int and 0<=value<=maximum


def digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}",value) is not None


def validate_result(mode, code, data, diagnostic, timed_out, expected, pins):
    """Reject failed/partial/oversized/unbound messages before accepting bytes.

    Trusted parent knows the fixture and expected occurrence sequence. A worker
    can still lie about execution or forge known fixture bytes; this validates
    data and protocol, not attestation or security of a compromised decoder.
    """
    require(type(code) is int and code==0 and timed_out is False and
            type(data) is bytes and 0<len(data)<=MAX_IPC and diagnostic==b"")
    try:
        result=json.loads(data.decode("utf-8"),object_pairs_hook=unique,parse_constant=constant)
    except (UnicodeError,ValueError,RecursionError) as exc:
        raise ValueError("Malformed decoder IPC") from exc
    require(type(result) is dict and result.get("mode")==mode and
            result.get("seccomp_filter_loaded") is True and digest(result.get("archive_sha256")))
    encoded=mode in ("encoded","external-encoded","external-encrypted")
    require(result.get("header_kind")==("encoded_header" if encoded else "plain_header"))
    if mode in REJECTED:
        require(set(result)=={"mode","compatibility_rejected","header_kind","archive_sha256",
                              "manifest_sha256","input_bytes","oracle_payload_sha256","volume_count",
                              "seccomp_filter_loaded"})
        require(pins is not None)
        archive,manifest,size,volumes=pins
        require(result["archive_sha256"]==archive and result["manifest_sha256"]==manifest and
                type(result["input_bytes"]) is int and result["input_bytes"]==size and
                type(result["volume_count"]) is int and result["volume_count"]==volumes)
        reasons={"Unsupported coder"} if mode=="external-unsupported" else {
            "One coder per folder required","Encrypted 7z coder unsupported"}
        require(result["compatibility_rejected"] in reasons and
                type(result["volume_count"]) is int and result["volume_count"]==1 and
                result["oracle_payload_sha256"]==[hashlib.sha256(b).hexdigest() for _,b,_,_ in expected])
        return result
    require(mode in POSITIVE and pins is not None)
    require(set(result)=={"version","mode","records","archive_sha256","manifest_sha256",
        "input_bytes","cursor","peak_rss_kib","cpu_seconds","decode_seconds",
        "output_payload_bytes","scratch_allocated_bytes","snapshot_rechecked",
        "seccomp_filter_loaded","solid","header_kind","volume_count",
        "external_oracle_matched","encoded_header_method","encoded_header_eof","native_exact_header"})
    archive,manifest,size,volumes=pins
    require(result["archive_sha256"]==archive and result["manifest_sha256"]==manifest and
            type(result["input_bytes"]) is int and result["input_bytes"]==size and
            type(result["volume_count"]) is int and result["volume_count"]==volumes)
    require(result["version"]=="libarchive 3.8.5" and
            result["solid"] is (mode not in ("non-solid","external-non-solid")) and
            result["external_oracle_matched"] is mode.startswith("external-"))
    require(result["native_exact_header"] is (mode=="external-encoded"))
    if mode=="external-encoded":
        require(result["encoded_header_method"]=="lzma1" and result["encoded_header_eof"] is False)
    elif mode=="encoded":
        require(result["encoded_header_method"]=="lzma2" and result["encoded_header_eof"] is True)
    else:
        require(result["encoded_header_method"] is None and result["encoded_header_eof"] is None)
    require(integer(result["peak_rss_kib"],256*1024) and
            integer(result["scratch_allocated_bytes"],1024*1024))
    for key in ("cpu_seconds","decode_seconds"):
        val=result[key]
        require(type(val) in (int,float) and 0<=val<=15 and math.isfinite(val))
    cursor=result["cursor"]
    require(type(cursor) is dict and cursor.get("closed") is True and
            cursor.get("budget_exhausted") is False)
    for key,cap in (("read_bytes",262144),("read_calls",256),("seek_calls",256),("operations",256)):
        require(integer(cursor.get(key),cap))
    require(cursor["operations"]==cursor["read_calls"]+cursor["seek_calls"])
    if mode=="disk-multipart":
        require(result["snapshot_rechecked"] is True and
                integer(cursor.get("physical_block_bytes"),4*1024*1024) and
                integer(cursor.get("physical_block_calls"),4096))
    else:
        require(result["snapshot_rechecked"] is None and result["scratch_allocated_bytes"]==0)
    records=result["records"]
    require(type(records) is list and len(records)==len(expected))
    total=0
    for ordinal,(record,(name,payload,timestamp,kind)) in enumerate(zip(records,expected)):
        require(type(record) is dict and set(record)=={"ordinal","kind","fixture_raw_utf16le_hex",
            "parsed_raw_utf16le_hex","converted_utf8_hex","size","mtime","crc32","sha256","payload_hex"})
        raw=name.encode("utf-16le").hex()
        converted=[name.encode("utf-8").hex()]
        if kind=="directory":
            converted.append((name+"/").encode("utf-8").hex())
        require(type(record["ordinal"]) is int and record["ordinal"]==ordinal and
                record["kind"]==kind and record["fixture_raw_utf16le_hex"]==raw and
                record["parsed_raw_utf16le_hex"]==raw and record["converted_utf8_hex"] in converted and
                type(record["mtime"]) is int and record["mtime"]==timestamp and
                integer(record["size"],MAX_OUTPUT) and record["size"]==len(payload))
        encoded_payload=record["payload_hex"]
        require(type(encoded_payload) is str and len(encoded_payload)==len(payload)*2 and
                re.fullmatch("[0-9a-f]*",encoded_payload) is not None)
        actual=bytes.fromhex(encoded_payload)
        total+=len(actual)
        require(total<=MAX_OUTPUT and actual==payload and
                integer(record["crc32"],0xffffffff) and record["crc32"]==zlib.crc32(actual) and
                record["sha256"]==hashlib.sha256(actual).hexdigest())
    require(type(result["output_payload_bytes"]) is int and result["output_payload_bytes"]==total)
    return result
