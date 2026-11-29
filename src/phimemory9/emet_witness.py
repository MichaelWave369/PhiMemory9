"""EMET E2: offline, exact-byte witness for disposable closed LivingStore pairs.

Reference only. No runtime admission, database opening, key persistence or authority.
Caller must ensure quiescence and retain the expected head independently.
"""
import hashlib
import hmac
import json
import re
from pathlib import Path

SCHEMA="phimemory9.emet.snapshot-witness.v1"
MAX_BYTES=8*1024*1024


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")


def mac(key,tag,raw):
    if type(key) is not bytes or len(key)!=32:
        raise ValueError("fixture key must be 32 bytes")
    return hmac.new(key,tag+b"\0"+raw,hashlib.sha256).hexdigest()


def snapshot(path,role,key):
    path=Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular closed fixture file required")
    if any(Path(str(path)+suffix).exists() or Path(str(path)+suffix).is_symlink()
           for suffix in ("-wal","-shm","-journal")):
        raise ValueError("active SQLite sidecar")
    with path.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES or not raw.startswith(b"SQLite format 3\x00"):
        raise ValueError("invalid fixture snapshot size or format")
    return mac(key,b"emet-pair-v1:"+role.encode("ascii"),raw)


def pair(main,guard,key):
    if Path(main).resolve()==Path(guard).resolve() or Path(main).samefile(guard):
        raise ValueError("distinct fixture files required")
    return [snapshot(main,"main",key),snapshot(guard,"guard",key)]


def checkpoint(main,guard,*,key,fixture,generation):
    if not isinstance(fixture,str) or not fixture.startswith("fixture:") or not fixture.isascii() or len(fixture)>96:
        raise ValueError("explicit synthetic fixture context required")
    if type(generation) is not int or not 1<=generation<=2**31-1:
        raise ValueError("invalid generation")
    body=[SCHEMA,fixture,generation,pair(main,guard,key)]
    return {"body":body,"mac":mac(key,b"emet-checkpoint-v1",canonical(body))}


def head(receipt):
    return hashlib.sha256(canonical(receipt)).hexdigest()


def verify(main,guard,receipt,*,key,fixture,generation,expected_head):
    """Compare with an externally pinned exact checkpoint. Never grants permission."""
    def result(reason):
        return {"matched":reason=="ok","reason":reason,"authority":"NONE","status":"HELD"}
    if not isinstance(receipt,dict) or set(receipt)!={"body","mac"}:
        return result("shape")
    body,sig=receipt["body"],receipt["mac"]
    if not isinstance(body,list) or len(body)!=4 or type(body[2]) is not int or not isinstance(sig,str) or re.fullmatch(r"[0-9a-f]{64}",sig) is None:
        return result("shape")
    if (not isinstance(body[0],str) or not isinstance(body[1],str) or
            not isinstance(body[3],list) or len(body[3])!=2 or
            any(not isinstance(v,str) or re.fullmatch(r"[0-9a-f]{64}",v) is None for v in body[3])):
        return result("shape")
    if not hmac.compare_digest(mac(key,b"emet-checkpoint-v1",canonical(body)),sig):
        return result("authentication")
    if body[:3]!=[SCHEMA,fixture,generation]:
        return result("context")
    if not isinstance(expected_head,str) or re.fullmatch(r"[0-9a-f]{64}",expected_head) is None or not hmac.compare_digest(head(receipt),expected_head):
        return result("head")
    try:
        observed=pair(main,guard,key)
    except (ValueError,OSError):
        return result("snapshot")
    if body[3]!=observed:
        return result("pair-mismatch")
    return result("ok")
