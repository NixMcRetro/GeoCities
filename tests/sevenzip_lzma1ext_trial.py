"""Test-only native LZMA1EXT probe for fixed tiny synthetic inputs.

Public liblzma ABI prefix from lzma/lzma12.h; library allocates and frees
the full options structure. No production decoder integration.
"""
import ctypes as C
import platform
import struct
import hashlib
import zlib
from geocities_rebuild.sevenzip_header import _Header, _streams, _read

LZMA1 = 0x4000000000000001
LZMA1EXT = 0x4000000000000002
END = (1 << 64) - 1


class Filter(C.Structure):
    _fields_ = [("id", C.c_uint64), ("options", C.c_void_p)]


class OptionsPrefix(C.Structure):
    _fields_ = [("dict_size", C.c_uint32), ("preset_dict", C.c_void_p),
                ("preset_dict_size", C.c_uint32), ("lc", C.c_uint32),
                ("lp", C.c_uint32), ("pb", C.c_uint32), ("mode", C.c_int),
                ("nice_len", C.c_uint32), ("mf", C.c_int), ("depth", C.c_uint32),
                ("ext_flags", C.c_uint32), ("ext_size_low", C.c_uint32),
                ("ext_size_high", C.c_uint32)]


def _check_abi():
    if (platform.system() != "Linux" or platform.machine() != "x86_64"
            or C.sizeof(C.c_void_p) != 8 or OptionsPrefix.ext_flags.offset != 48):
        raise ValueError("Unsupported native trial ABI")


def preload(*, exact_version=False):
    _check_abi()
    lib = C.CDLL("liblzma.so.5")
    lib.lzma_version_number.restype = C.c_uint32
    lib.lzma_version_string.restype = C.c_char_p
    version = lib.lzma_version_number()
    if not 50040000 <= version < 60000000 or (exact_version and version != 50080032):
        raise ValueError("Unsupported native liblzma version")
    lib.lzma_properties_decode.argtypes = [C.POINTER(Filter), C.c_void_p,
                                         C.c_void_p, C.c_size_t]
    lib.lzma_properties_decode.restype = C.c_int
    lib.lzma_filters_free.argtypes = [C.POINTER(Filter), C.c_void_p]
    lib.lzma_filters_free.restype = None
    lib.lzma_raw_buffer_decode.argtypes = [C.POINTER(Filter), C.c_void_p,
        C.c_void_p, C.POINTER(C.c_size_t), C.c_size_t, C.c_void_p,
        C.POINTER(C.c_size_t), C.c_size_t]
    lib.lzma_raw_buffer_decode.restype = C.c_int
    return lib


def decode(packed, *, dictionary, lc, lp, pb, size, allow_eos=False, _library=None):
    if (type(packed) is not bytes or not 0 < len(packed) <= 65536
            or any(type(n) is not int for n in (dictionary, lc, lp, pb, size))
            or not 4096 <= dictionary <= 8*1024*1024
            or not 0 <= lc <= 4 or not 0 <= lp <= 4 or lc+lp > 4
            or not 0 <= pb <= 4 or not 0 < size <= 65536
            or type(allow_eos) is not bool):
        raise ValueError("Native synthetic trial bounds")
    lib = _library if _library is not None else preload()
    filters = (Filter*2)(Filter(LZMA1, None), Filter(END, None))
    props = bytes([(pb*5+lp)*9+lc])+struct.pack("<I",dictionary)
    ret = lib.lzma_properties_decode(filters, None, props, len(props))
    if ret or not filters[0].options:
        lib.lzma_filters_free(filters,None)
        raise ValueError("Native LZMA1 properties rejected")
    try:
        opt = C.cast(filters[0].options,C.POINTER(OptionsPrefix)).contents
        if (opt.dict_size,opt.lc,opt.lp,opt.pb)!=(dictionary,lc,lp,pb):
            raise ValueError("Native options ABI mismatch")
        opt.ext_flags = int(allow_eos)
        opt.ext_size_low, opt.ext_size_high = size, 0
        filters[0].id = LZMA1EXT
        ip,op = C.c_size_t(),C.c_size_t()
        out = C.create_string_buffer(size+1)
        ret = lib.lzma_raw_buffer_decode(filters,None,packed,C.byref(ip),
                                        len(packed),out,C.byref(op),len(out))
        if ip.value>len(packed) or op.value>len(out):
            raise ValueError("Invalid native positions")
        return {"version":lib.lzma_version_string().decode("ascii"),
                "return":ret,"consumed":ip.value,"produced":op.value,
                "available":len(packed),"expected":size,
                "exact":ret==0 and ip.value==len(packed) and op.value==size,
                "plain":out.raw[:op.value]}
    finally:
        lib.lzma_filters_free(filters,None)

def verify_exact(cursor, report, library=None):
    """Verify a whole pinned archive's encoded LZMA1 header, not member data."""
    report = cursor._bound_report(report)
    nxt = report["next_header"]
    if not 0 < nxt["size"] <= 65536:
        raise ValueError("Native outer header bound")
    outer = _read(cursor,nxt["offset"],nxt["size"])
    if hashlib.sha256(outer).hexdigest() != nxt["sha256"]:
        raise ValueError("Native outer header pin")
    h = _Header(outer)
    h.expect(23)
    folders, streams = _streams(h,65536,encoded_header=True)
    h.done()
    if len(folders)!=1 or len(streams)!=1:
        raise ValueError("Native encoded stream count")
    f=folders[0]
    if (f["method"]!="lzma1" or f["packed_offset"]<32
            or not 0<f["packed_size"]<=65536
            or f["packed_offset"]+f["packed_size"]!=nxt["offset"]):
        raise ValueError("Native packed extent")
    packed=_read(cursor,f["packed_offset"],f["packed_size"])
    if f["packed_crc32"] is not None and zlib.crc32(packed)!=f["packed_crc32"]:
        raise ValueError("Native packed CRC")
    result=decode(packed,dictionary=f["dictionary"],lc=f["lc"],lp=f["lp"],
        pb=f["pb"],size=f["unpack_size"],allow_eos=True,_library=library)
    if not result["exact"]:
        raise ValueError("Native exact compressed consumption")
    plain=result["plain"]
    if streams[0]["crc32"] is None or zlib.crc32(plain)!=streams[0]["crc32"]:
        raise ValueError("Native decoded CRC")
    cursor.seek(0)
    return hashlib.sha256(plain).hexdigest()
