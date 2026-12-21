import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from phiresidency.lifecycle import Preservation
from phiresidency.preservation import Checkpoint,Vault

class PreservationTests(unittest.TestCase):
    def test_p1_only_and_authorization_boundaries(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"separate.sqlite"
            v=Vault(p)
            q=Checkpoint("one","tab-1","local","tabs","mv3.1","tab",Preservation.P1,0,20)
            with self.assertRaises(ValueError): v.save_identity(q,operator_consent=False)
            with self.assertRaises(ValueError): v.save_identity(replace(q,preservation=Preservation.P4),operator_consent=True)
            fp=v.save_identity(q,operator_consent=True)
            self.assertEqual(v.save_identity(q,operator_consent=True),fp)
            with self.assertRaises(ValueError): v.save_identity(replace(q,adapter_version="next"),operator_consent=True)
            self.assertEqual(Vault(p).restore_manifest("one","wrong","mv3.1",10)[1].status,"UNAVAILABLE")
            m,r=Vault(p).restore_manifest("one","local","mv3.1",10)
            self.assertEqual(m,q);self.assertEqual(r.guarantee,Preservation.P1)
            self.assertFalse(r.equivalent)
            self.assertEqual(v.restore_manifest("one","local","mv3.1",20)[1].status,"EXPIRED_OR_FUTURE")
            self.assertEqual(v.restore_manifest("one","local","new",10)[1].status,"INCOMPATIBLE_ADAPTER")
    def test_interrupted_commit_existing_store_and_corruption(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"vault.sqlite"; v=Vault(p)
            q=Checkpoint("one","tab","local","tabs","mv3","tab",Preservation.P1,0,10)
            v.save_identity(q,operator_consent=True)
            with closing(sqlite3.connect(p)) as x:
                x.execute("UPDATE vault_checkpoint SET pin='bad'")
                # Closing without commit simulates interrupted uncommitted persistence.
            self.assertEqual(Vault(p).restore_manifest("one","local","mv3",1)[1].status,"IDENTITY_MANIFEST_RETRIEVED")
            with closing(sqlite3.connect(p)) as x, x: x.execute("UPDATE vault_checkpoint SET pin='bad'")
            self.assertEqual(Vault(p).restore_manifest("one","local","mv3",1)[1].status,"CORRUPT")
            original=Path(t)/"memory.sqlite"
            with closing(sqlite3.connect(original)) as x,x: x.execute("CREATE TABLE memories(x TEXT)")
            before=original.read_bytes()
            with self.assertRaises(ValueError): Vault(original)
            self.assertEqual(original.read_bytes(),before)
