import io
import struct
import sys
import unittest
from phiresidency.native import (MAX_FRAME,PROTOCOL,encode_frame,read_frame,
                                 response,serve_once,system_sample)
ORIGIN="chrome-extension://"+"a"*32+"/"

class NativeTests(unittest.TestCase):
    def test_scoped_native_read_receipt(self):
        def sample():return {"classification":"SYNTHETIC"}
        q={"schema":PROTOCOL,"id":"job-1","op":"sample"}
        a=response(q,ORIGIN,ORIGIN,sampler=sample)
        self.assertEqual(a["sample"]["classification"],"SYNTHETIC")
        self.assertTrue(a["read_only"])
        self.assertFalse(a["server_listener"])
        for bad in [{"schema":PROTOCOL,"id":"a","op":"kill"},{**q,"pid":123}]:
            with self.assertRaises(ValueError): response(bad,ORIGIN,ORIGIN,sampler=sample)
        with self.assertRaises(ValueError): response(q,"https://bad.example/",ORIGIN,sampler=sample)
    def test_size_truncation_duplicate_keys_and_generic_refusal(self):
        duplicate=b'{"schema":1,"schema":2}'
        for raw in [b"",struct.pack("<I",MAX_FRAME+1),struct.pack("<I",15)+b"short",
                    struct.pack("<I",len(duplicate))+duplicate]:
            out=io.BytesIO();serve_once(io.BytesIO(raw),out,ORIGIN,ORIGIN)
            self.assertEqual(read_frame(io.BytesIO(out.getvalue())),{"schema":PROTOCOL,"error":"REFUSED","authority":"none"})
        q={"schema":PROTOCOL,"id":"probe","op":"capabilities"}
        self.assertEqual(read_frame(io.BytesIO(encode_frame(q))),q)
    def test_actual_host_measurement_scope(self):
        d=system_sample()
        self.assertEqual(d["mutations"],0)
        self.assertIsNone(d["metrics"]["gpu_resident"]["value"])
        self.assertIsNone(d["metrics"]["chrome_process_tree_private"]["value"])
        if sys.platform=="win32":
            self.assertEqual(d["classification"],"OBSERVED_OS")
            for key in ["physical_total","system_commit","commit_limit","companion_private_commit"]:
                self.assertGreater(d["metrics"][key]["value"],0)
            self.assertLessEqual(d["metrics"]["physical_available"]["value"],d["metrics"]["physical_total"]["value"])
        else:
            self.assertEqual(d["classification"],"UNAVAILABLE")
