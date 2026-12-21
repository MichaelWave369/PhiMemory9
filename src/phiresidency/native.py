"""Read-only Windows memory telemetry; strict one-request Chrome stdio protocol."""
import argparse
import ctypes
from ctypes import wintypes
import io
import json
import platform
import re
import struct
import sys
import time

PROTOCOL="phiresidency.native.v1"
MAX_FRAME=8192
ORIGIN=re.compile(r"chrome-extension://[a-p]{32}/")

class PerformanceInfo(ctypes.Structure):
    _fields_=[("cb",wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in
        ("CommitTotal","CommitLimit","CommitPeak","PhysicalTotal","PhysicalAvailable","SystemCache",
         "KernelTotal","KernelPaged","KernelNonpaged","PageSize")]+[(n,wintypes.DWORD) for n in
        ("HandleCount","ProcessCount","ThreadCount")]

class ProcessMemory(ctypes.Structure):
    _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in
        ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage",
         "QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage","PrivateUsage")]

def point(value,unit,method):
    return {"value":value,"unit":unit,"method":method,"status":"OBSERVED" if value is not None else "UNAVAILABLE"}

def system_sample():
    metrics={k:point(None,u,"not qualified") for k,u in [
        ("physical_total","bytes"),("physical_available","bytes"),("system_commit","bytes"),
        ("commit_limit","bytes"),("companion_working_set","bytes"),("companion_private_commit","bytes"),
        ("companion_page_faults","count"),("paging_pressure","unavailable"),("cpu_utilization","unavailable"),
        ("chrome_process_tree_private","bytes"),("gpu_resident","bytes"),("ollama_resident","bytes")]}
    sources=[]
    if sys.platform=="win32":
        try:
            dll=ctypes.WinDLL("psapi",use_last_error=True)
            perf=dll.GetPerformanceInfo
            perf.argtypes=(ctypes.POINTER(PerformanceInfo),wintypes.DWORD); perf.restype=wintypes.BOOL
            p=PerformanceInfo()
            p.cb=ctypes.sizeof(p)
            if perf(ctypes.byref(p),p.cb) and p.PageSize:
                for key,raw in (("physical_total",p.PhysicalTotal),("physical_available",p.PhysicalAvailable),
                                ("system_commit",p.CommitTotal),("commit_limit",p.CommitLimit)):
                    metrics[key]=point(p.PageSize*raw,"bytes","GetPerformanceInfo pages × system page size")
                sources.append("GetPerformanceInfo")
            get=ctypes.WinDLL("kernel32",use_last_error=True).GetCurrentProcess
            get.argtypes=();get.restype=wintypes.HANDLE
            pm=dll.GetProcessMemoryInfo
            pm.argtypes=(wintypes.HANDLE,ctypes.POINTER(ProcessMemory),wintypes.DWORD);pm.restype=wintypes.BOOL
            m=ProcessMemory();m.cb=ctypes.sizeof(m)
            if pm(get(),ctypes.byref(m),m.cb):
                metrics["companion_working_set"]=point(m.WorkingSetSize,"bytes","GetProcessMemoryInfo self only")
                metrics["companion_private_commit"]=point(m.PrivateUsage,"bytes","GetProcessMemoryInfo self only")
                metrics["companion_page_faults"]=point(m.PageFaultCount,"count","GetProcessMemoryInfo self only, not disk reads")
                sources.append("GetProcessMemoryInfo:self")
        except (OSError,AttributeError):
            pass
    return {"classification":"OBSERVED_OS" if sources else "UNAVAILABLE","platform":sys.platform,
            "arch":platform.machine(),"captured_unix_ms":time.time_ns()//1_000_000,
            "metrics":metrics,"sources":sources,"mutations":0,"process_scope":"SELF_ONLY"}

def _pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate JSON key")
        d[k]=v
    return d

def read_frame(src):
    h=src.read(4)
    if len(h)!=4: raise ValueError("missing frame header")
    n,=struct.unpack("<I",h)
    if not 1<=n<=MAX_FRAME: raise ValueError("frame too large")
    data=src.read(n)
    if len(data)!=n: raise ValueError("truncated frame")
    return json.loads(data.decode("utf-8"),object_pairs_hook=_pairs)

def encode_frame(data):
    b=json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    if len(b)>MAX_FRAME: raise ValueError("response frame too large")
    return struct.pack("<I",len(b))+b

def response(request,actual_origin,expected_origin,*,sampler=system_sample):
    if not isinstance(expected_origin,str) or not ORIGIN.fullmatch(expected_origin) or actual_origin!=expected_origin:
        raise ValueError("origin not authorized")
    if not isinstance(request,dict) or set(request)!={"schema","id","op"} or request["schema"]!=PROTOCOL:
        raise ValueError("invalid request")
    rid=request["id"]
    if not isinstance(rid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",rid) or request["op"] not in ("capabilities","sample"):
        raise ValueError("invalid ID or operation")
    report={"schema":PROTOCOL,"id":rid,"authority":"none","supported_ops":["capabilities","sample"],
            "transport":"framed_local_stdio","read_only":True,"server_listener":False}
    if request["op"]=="sample": report["sample"]=sampler()
    return report

def serve_once(src,dest,actual_origin,expected_origin):
    try:
        if not isinstance(expected_origin,str) or not ORIGIN.fullmatch(expected_origin) or actual_origin!=expected_origin:
            raise ValueError("origin not authorized")
        out=response(read_frame(src),actual_origin,expected_origin)
    except (ValueError,TypeError,UnicodeError,RecursionError):
        out={"schema":PROTOCOL,"error":"REFUSED","authority":"none"}
    dest.write(encode_frame(out));dest.flush()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--diagnostics",action="store_true")
    p.add_argument("--origin")
    p.add_argument("--allowed-origin")
    a=p.parse_args()
    if a.diagnostics:
        print(json.dumps(system_sample(),sort_keys=True))
    else:
        serve_once(sys.stdin.buffer,sys.stdout.buffer,a.origin,a.allowed_origin)
if __name__=="__main__":
    main()
