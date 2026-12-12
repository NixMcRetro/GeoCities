"""Bounded sealed synthetic fixture transport for Linux x86-64 CI only."""
import fcntl
import os
import struct

MAX_PACKET=65536
MAX_VOLUMES=32
MAGIC=b"GC7Z"
SEALS=(fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)


def pack_parts(parts):
    if not 1<=len(parts)<=MAX_VOLUMES or any(type(p) is not bytes or not p for p in parts):
        raise ValueError("Invalid synthetic volume list")
    size=8+4*len(parts)+sum(map(len,parts))
    if size>MAX_PACKET:
        raise ValueError("Synthetic packet budget exceeded")
    return MAGIC+struct.pack("<I",len(parts))+b"".join(
        struct.pack("<I",len(p))+p for p in parts)


def unpack_parts(raw):
    if type(raw) is not bytes or not 8<=len(raw)<=MAX_PACKET or raw[:4]!=MAGIC:
        raise ValueError("Invalid synthetic packet")
    count=struct.unpack_from("<I",raw,4)[0]
    if not 1<=count<=MAX_VOLUMES:
        raise ValueError("Invalid volume count")
    parts=[]
    pos=8
    for _ in range(count):
        if len(raw)-pos<4:
            raise ValueError("Truncated volume length")
        size=struct.unpack_from("<I",raw,pos)[0]
        pos+=4
        if not 0<size<=len(raw)-pos:
            raise ValueError("Invalid volume extent")
        parts.append(raw[pos:pos+size])
        pos+=size
    if pos!=len(raw):
        raise ValueError("Unexpected packet tail")
    return parts


def seal_packet(raw):
    unpack_parts(raw)
    fd=os.memfd_create("geocities-synthetic-input",os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        offset=0
        while offset<len(raw):
            n=os.write(fd,raw[offset:])
            if n<=0:
                raise ValueError("Short input write")
            offset+=n
        fcntl.fcntl(fd,fcntl.F_ADD_SEALS,SEALS)
        if fcntl.fcntl(fd,fcntl.F_GET_SEALS)!=SEALS:
            raise ValueError("Input seals missing")
        os.lseek(fd,0,os.SEEK_SET)
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_packet(fd):
    try:
        seals=fcntl.fcntl(fd,fcntl.F_GET_SEALS)
    except OSError as exc:
        raise ValueError("Sealed input required") from exc
    if seals!=SEALS:
        raise ValueError("Sealed input required")
    size=os.fstat(fd).st_size
    if not 8<=size<=MAX_PACKET:
        raise ValueError("Input packet budget exceeded")
    raw=os.pread(fd,size+1,0)
    if len(raw)!=size:
        raise ValueError("Input packet size mismatch")
    return unpack_parts(raw)
