"""Stores deliveries and events in SQLite, so they survive a restart of the SCADA."""
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS deliveries (
    run INTEGER, sequence INTEGER, time REAL, package_id INTEGER, height TEXT, cycle_s REAL,
    PRIMARY KEY (run, sequence)
);
CREATE INDEX IF NOT EXISTS deliveries_time ON deliveries (time);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, time REAL, kind TEXT, text TEXT
);
"""


class Historian:
    def __init__(self, path):
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.executescript(SCHEMA)
        row = self._db.execute(
            "SELECT run, MAX(sequence) FROM deliveries WHERE run = (SELECT MAX(run) FROM deliveries)"
        ).fetchone()
        self._run = row[0] or 1
        self._last = row[1] or 0

    def add_event(self, kind, text):
        with self._lock, self._db:
            self._db.execute("INSERT INTO events (time, kind, text) VALUES (?, ?, ?)",
                             (time.time(), kind, text))

    def store_deliveries(self, total, deliveries):
        """Adds the lines that are not stored yet. The PLC keeps the last few deliveries,
        so nothing is missing after a short connection loss."""
        if total < self._last:              # PLC was restarted and counts from 0 again
            self._run += 1
            self._last = 0
        if total == self._last:
            return

        new = [d for d in deliveries if d["sequence"] > self._last]
        missing = total - self._last - len(new)
        with self._lock, self._db:
            self._db.executemany(
                "INSERT OR IGNORE INTO deliveries VALUES (?, ?, ?, ?, ?, ?)",
                [(self._run, d["sequence"], time.time(), d["package_id"], d["height"], d["cycle_s"])
                 for d in new])
        self._last = total
        if missing > 0:
            self.add_event("system", f"{missing} deliveries happened while the SCADA was offline "
                                     "and have no details")

    def deliveries(self, since=0.0, limit=100000):
        return self._rows("SELECT time, package_id, height, cycle_s FROM deliveries "
                          "WHERE time >= ? ORDER BY time DESC, sequence DESC LIMIT ?", since, limit)

    def events(self, limit=100):
        return self._rows("SELECT time, kind, text FROM events ORDER BY id DESC LIMIT ?", limit)

    def per_minute(self, minutes=30):
        """Deliveries per minute and height, oldest first, including empty minutes."""
        now = int(time.time() // 60)
        buckets = {now - i: {"minute": (now - i) * 60, "high": 0, "low": 0}
                   for i in reversed(range(minutes))}
        for row in self.deliveries(since=(now - minutes + 1) * 60):
            bucket = buckets.get(int(row["time"] // 60))
            if bucket:
                bucket[row["height"]] += 1
        return list(buckets.values())

    def close(self):
        with self._lock:
            self._db.close()

    def _rows(self, sql, *values):
        with self._lock:
            cursor = self._db.execute(sql, values)
            names = [column[0] for column in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]
