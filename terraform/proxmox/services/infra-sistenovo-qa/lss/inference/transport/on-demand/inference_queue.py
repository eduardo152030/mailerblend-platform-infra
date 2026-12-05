"""Durable FIFO admission journal for bounded, synthetic LSS fixture requests."""

from contextlib import contextmanager
import sqlite3
import json

FIXTURE = "synthetic-guardian"


class QueueUnavailable(Exception):
    pass


class InferenceQueue:
    def __init__(self, path, *, capacity=4, ttl=1800):
        if not 1 <= capacity <= 32 or not 1 <= ttl <= 7200:
            raise ValueError("Invalid queue limits")
        self.path, self.capacity, self.ttl = path, capacity, ttl
        with self.transaction() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS requests (
                    sequence INTEGER PRIMARY KEY,
                    id TEXT NOT NULL UNIQUE,
                    fixture TEXT NOT NULL,
                    expires INTEGER NOT NULL,
                    phase TEXT NOT NULL CHECK(phase IN ('pending', 'active'))
                )
            """)
            db.execute("""CREATE TABLE IF NOT EXISTS receipts (
                id TEXT PRIMARY KEY, expires INTEGER NOT NULL, result TEXT NOT NULL
            )""")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS single_active ON requests(phase) WHERE phase='active'")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=2)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def enqueue(self, request_id, fixture, now):
        if fixture != FIXTURE or not isinstance(request_id, str) or not 1 <= len(request_id) <= 64:
            raise ValueError("Invalid fixture request")
        with self.transaction() as db:
            self.expire(db, now)
            if db.execute("SELECT 1 FROM requests WHERE id=? UNION SELECT 1 FROM receipts WHERE id=?", (request_id, request_id)).fetchone():
                return
            size, = db.execute("SELECT count(*) FROM requests WHERE phase='pending'").fetchone()
            if size >= self.capacity:
                raise QueueUnavailable("queue_full")
            db.execute("INSERT INTO requests(id,fixture,expires,phase) VALUES (?,?,?,'pending')",
                       (request_id, fixture, now + self.ttl))

    @staticmethod
    def expire(db, now):
        db.execute("DELETE FROM requests WHERE phase='pending' AND expires<=?", (now,))
        db.execute("DELETE FROM receipts WHERE expires<=?", (now,))


    def claim(self, now, *, capacity_verified):
        with self.transaction() as db:
            self.expire(db, now)
            if not capacity_verified or db.execute("SELECT 1 FROM requests WHERE phase='active'").fetchone():
                return None
            row = db.execute("SELECT id,fixture FROM requests WHERE phase='pending' ORDER BY sequence LIMIT 1").fetchone()
            if row:
                db.execute("UPDATE requests SET phase='active' WHERE id=?", (row[0],))
            return row

    def cancel(self, request_id):
        with self.transaction() as db:
            return db.execute("DELETE FROM requests WHERE id=? AND phase='pending'", (request_id,)).rowcount == 1

    def reconcile(self, request_id, *, workload_terminated, cleanup_verified):
        if not workload_terminated or not cleanup_verified:
            raise QueueUnavailable("workload_not_reconciled")
        with self.transaction() as db:
            return db.execute("DELETE FROM requests WHERE id=? AND phase='active'", (request_id,)).rowcount == 1

    def status(self, request_id, now):
        with self.transaction() as db:
            self.expire(db, now)
            item = db.execute("SELECT phase FROM requests WHERE id=?", (request_id,)).fetchone()
            if item:
                return {"phase": item[0]}
            receipt = db.execute("SELECT result FROM receipts WHERE id=?", (request_id,)).fetchone()
            return json.loads(receipt[0]) if receipt else None

    def expires_at(self, request_id):
        with self.transaction() as db:
            return db.execute("SELECT expires FROM requests WHERE id=?", (request_id,)).fetchone()[0]

    def complete(self, request_id, result, now):
        with self.transaction() as db:
            if db.execute("DELETE FROM requests WHERE id=? AND phase='active'", (request_id,)).rowcount != 1:
                raise QueueUnavailable("active_request_missing")
            db.execute("INSERT INTO receipts VALUES (?,?,?)", (request_id, now + self.ttl, json.dumps(result)))
            db.execute("DELETE FROM receipts WHERE rowid NOT IN (SELECT rowid FROM receipts ORDER BY rowid DESC LIMIT 64)")
