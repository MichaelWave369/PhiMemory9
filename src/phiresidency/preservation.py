"""A separate transactional preservation ledger, never an app-state capture."""
from dataclasses import asdict,dataclass
import json
import os
import tempfile
from pathlib import Path
import sqlite3
from contextlib import closing
from .lifecycle import Preservation,digest,identifier,uint

APP_ID=1346918739
SCHEMA=1
MAX_RECORDS=2048

@dataclass(frozen=True)
class Checkpoint:
    checkpoint_id:str
    resource_id:str
    owner:str
    adapter:str
    adapter_version:str
    resource_kind:str
    preservation:Preservation
    created_tick:int
    expires_tick:int
    schema:int=SCHEMA
    def __post_init__(self):
        for x in (self.checkpoint_id,self.resource_id,self.owner,self.adapter,self.adapter_version,self.resource_kind): identifier(x)
        if self.schema!=SCHEMA or not isinstance(self.preservation,Preservation): raise ValueError("checkpoint schema or class")
        if uint(self.created_tick)>=uint(self.expires_tick): raise ValueError("invalid expiration")
    @property
    def fingerprint(self): return digest(asdict(self))

@dataclass(frozen=True)
class RestoreReceipt:
    checkpoint_id:str
    checkpoint_sha256:str|None
    status:str
    guarantee:Preservation
    authority:str="none"
    equivalent:bool=False

class Vault:
    """Dedicated absolute operator-chosen path; no external agents or implicit use."""
    def __init__(self,path):
        self.path=Path(path)
        if not self.path.is_absolute() or self.path.is_symlink() or not self.path.parent.is_dir():
            raise ValueError("dedicated absolute checkpoint path required")
        if self.path.exists():
            self._readonly_check()
            return
        fd,temporary=tempfile.mkstemp(prefix=".residency-vault-",dir=self.path.parent)
        os.close(fd)
        try:
            with closing(sqlite3.connect(temporary)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE vault_checkpoint(id TEXT PRIMARY KEY, body TEXT NOT NULL, pin TEXT NOT NULL)")
                db.execute(f"PRAGMA application_id={APP_ID}")
                db.execute(f"PRAGMA user_version={SCHEMA}")
            try:
                # Create the completed file atomically; never replace a preexisting database.
                os.link(temporary,self.path)
            except FileExistsError:
                self._readonly_check()
        finally:
            Path(temporary).unlink(missing_ok=True)

    def _readonly_check(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=ro",uri=True)) as db:
            self._check(db)

    @staticmethod
    def _check(db):
        app=db.execute("PRAGMA application_id").fetchone()[0]
        schema=db.execute("PRAGMA user_version").fetchone()[0]
        names=db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1").fetchall()
        if (app,schema,names)!=(APP_ID,SCHEMA,[("vault_checkpoint",)]):
            raise ValueError("not a compatible independent vault")

    def _open(self):
        if self.path.is_symlink(): raise ValueError("vault path replaced")
        db=sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)
        try: self._check(db)
        except BaseException:
            db.close()
            raise
        return db

    def save_identity(self,checkpoint,*,operator_consent):
        if operator_consent is not True or not isinstance(checkpoint,Checkpoint):
            raise ValueError("local operator consent required")
        if checkpoint.preservation!=Preservation.P1:
            raise ValueError("unsupported state capture")
        body=json.dumps(asdict(checkpoint),sort_keys=True,separators=(",",":"))
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old=db.execute("SELECT pin,body FROM vault_checkpoint WHERE id=?",(checkpoint.checkpoint_id,)).fetchone()
            if old:
                if old!=(checkpoint.fingerprint,body): raise ValueError("checkpoint identity conflict")
                return old[0]
            if db.execute("SELECT COUNT(*) FROM vault_checkpoint").fetchone()[0]>=MAX_RECORDS: raise ValueError("checkpoint store full")
            db.execute("INSERT INTO vault_checkpoint VALUES(?,?,?)",(checkpoint.checkpoint_id,body,checkpoint.fingerprint))
        return checkpoint.fingerprint

    def restore_manifest(self,key,owner,adapter_version,now):
        for x in (key,owner,adapter_version): identifier(x)
        uint(now)
        with closing(self._open()) as db:
            row=db.execute("SELECT body,pin FROM vault_checkpoint WHERE id=?",(key,)).fetchone()
        denied=lambda reason: (None,RestoreReceipt(key,None,reason,Preservation.P0))
        if row is None: return denied("UNAVAILABLE")
        body,pin=row
        try:
            if len(body)>4096: raise ValueError("body size")
            raw=json.loads(body)
            raw["preservation"]=Preservation(raw["preservation"])
            m=Checkpoint(**raw)
            if m.checkpoint_id!=key or m.fingerprint!=pin or m.preservation!=Preservation.P1: return denied("CORRUPT")
        except (ValueError,KeyError,TypeError,RecursionError): return denied("CORRUPT")
        if owner!=m.owner: return denied("UNAVAILABLE")
        if now<m.created_tick or now>=m.expires_tick: return denied("EXPIRED_OR_FUTURE")
        if m.adapter_version!=adapter_version: return denied("INCOMPATIBLE_ADAPTER")
        # This returns an identity manifest only, never opens/reloads an app.
        return m,RestoreReceipt(key,pin,"IDENTITY_MANIFEST_RETRIEVED",Preservation.P1)
