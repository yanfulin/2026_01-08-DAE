
import sqlite3, os, time, json
from typing import Any, Dict, List

SCHEMA_SQL = '''
CREATE TABLE IF NOT EXISTS evidence (
  evidence_ref TEXT PRIMARY KEY,
  created_at REAL NOT NULL,
  kind TEXT NOT NULL,
  payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
  attempt_id TEXT PRIMARY KEY,
  created_at REAL NOT NULL,
  intent_type TEXT NOT NULL,
  source TEXT NOT NULL,
  verdict TEXT NOT NULL,
  reason_code TEXT NOT NULL,
  policy_id TEXT,
  evidence_ref TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS deny_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at REAL NOT NULL,
  scope TEXT NOT NULL,
  bucket_id TEXT NOT NULL,
  deny_reason TEXT NOT NULL,
  attempt_id TEXT,
  evidence_ref TEXT
);
'''

class EvidenceStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init()

    def _conn(self):
        return sqlite3.connect(self.db_path)

    def _init(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA_SQL)

    def put_evidence(self, evidence_ref: str, kind: str, payload: Dict[str, Any]) -> str:
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO evidence(evidence_ref, created_at, kind, payload_json) VALUES (?,?,?,?)",
                    (evidence_ref, time.time(), kind, json.dumps(payload, ensure_ascii=False)),
                )
        finally:
            conn.close()
        return evidence_ref

    def record_attempt(self, attempt: Dict[str, Any]) -> None:
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO attempts(attempt_id, created_at, intent_type, source, verdict, reason_code, policy_id, evidence_ref) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        attempt["attempt_id"],
                        time.time(),
                        attempt["intent_type"],
                        attempt["source"],
                        attempt["verdict"],
                        attempt["reason_code"],
                        attempt.get("policy_id"),
                        attempt["evidence_ref"],
                    ),
                )
        finally:
            conn.close()

    def add_deny_event(self, scope: str, bucket_id: str, deny_reason: str, attempt_id: str | None, evidence_ref: str | None):
        conn = self._conn()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO deny_events(created_at, scope, bucket_id, deny_reason, attempt_id, evidence_ref) VALUES (?,?,?,?,?,?)",
                    (time.time(), scope, bucket_id, deny_reason, attempt_id, evidence_ref),
                )
        finally:
            conn.close()

    def list_denies_since(self, since_ts: float, scope: str | None = None) -> List[Dict[str, Any]]:
        q = "SELECT created_at, scope, bucket_id, deny_reason, attempt_id, evidence_ref FROM deny_events WHERE created_at >= ?"
        params = [since_ts]
        if scope:
            q += " AND scope = ?"
            params.append(scope)
        q += " ORDER BY created_at DESC"
        rows = []
        conn = self._conn()
        try:
            cursor = conn.cursor()
            for r in cursor.execute(q, params):
                rows.append({
                    "created_at": r[0],
                    "scope": r[1],
                    "bucket_id": r[2],
                    "deny_reason": r[3],
                    "attempt_id": r[4],
                    "evidence_ref": r[5],
                })
        finally:
            conn.close()
        return rows
