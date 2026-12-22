"""Data layer: synthetic signal simulator, user store, and SQLite reporting."""
import csv
import hashlib
import hmac
import math
import os
import random
import sqlite3
import time
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Contact:
    id: int
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    rotor_hz: float
    rf_link: bool
    jammed: bool = False

    @property
    def distance(self) -> float:
        return math.hypot(self.x, self.y)


@dataclass
class SignalEvent:
    event_id: str
    timestamp: str
    contact_id: int
    frequency_mhz: float
    power_dbm: float
    rotor_hz: float
    rf_link: bool
    distance: float
    spectrum: List[float] = field(default_factory=list)
    source_kind: str = "unknown"


class RadarSimulator:
    def __init__(self, seed=None, max_range=1000):
        self.rng = random.Random(seed)
        self.max_range = max_range
        self.contacts: List[Contact] = []
        self.next_id = 1
        self.next_event_num = 1
        self.running = True

    def start(self):
        self.running = True

    def stop(self):
        self.running = False

    def spawn(self, kind: Optional[str] = None) -> Contact:
        r = self.rng
        kind = kind or r.choice(["drone", "bird"])
        angle = r.uniform(0, math.tau)
        x, y = self.max_range * math.cos(angle), self.max_range * math.sin(angle)
        speed = r.uniform(12, 25) if kind == "drone" else r.uniform(6, 15)
        contact = Contact(
            id=self.next_id, kind=kind, x=x, y=y,
            vx=-x / self.max_range * speed, vy=-y / self.max_range * speed,
            rotor_hz=r.uniform(60, 120) if kind == "drone" else r.uniform(3, 12),
            rf_link=(kind == "drone"),
        )
        self.next_id += 1
        self.contacts.append(contact)
        return contact

    def step(self, dt: float) -> List[Contact]:
        if not self.running:
            return list(self.contacts)
        for c in self.contacts:
            if c.jammed:
                c.vx *= 0.6
                c.vy *= 0.6
            elif c.kind == "bird":
                c.vx += self.rng.uniform(-2, 2)
                c.vy += self.rng.uniform(-2, 2)
            c.x += c.vx * dt
            c.y += c.vy * dt
        self.contacts = [c for c in self.contacts
                         if c.distance <= self.max_range * 1.05
                         and not (c.jammed and math.hypot(c.vx, c.vy) < 0.5)]
        return list(self.contacts)

    def generate_spectrum(self, contacts: List[Contact], bins: int = 48) -> List[float]:
        r = self.rng
        spectrum = [round(r.uniform(-95.0, -88.0), 1) for _ in range(bins)]
        for c in contacts:
            if c.rf_link and not c.jammed:
                center = (c.id * 7 + int(c.distance / 50)) % bins
                peak = max(-75.0, min(-30.0, -35.0 - (c.distance / self.max_range) * 40.0))
                for offset in (-2, -1, 0, 1, 2):
                    idx = center + offset
                    if 0 <= idx < bins:
                        value = round(peak - abs(offset) * 10.0 + r.uniform(-2.0, 2.0), 1)
                        if value > spectrum[idx]:
                            spectrum[idx] = value
        return spectrum

    def make_signal_event(self, contact: Contact, spectrum: Optional[List[float]] = None) -> SignalEvent:
        event_id = f"EVT-{self.next_event_num:04d}"
        self.next_event_num += 1
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        frequency = 2400.0 + ((contact.id * 11.5) % 80.0) if contact.rf_link else 0.0
        power = -35.0 - (contact.distance / self.max_range) * 40.0 if contact.rf_link else -92.0
        if spectrum is None:
            spectrum = self.generate_spectrum([contact])
        return SignalEvent(event_id, timestamp, contact.id, round(frequency, 1),
                           round(power, 1), round(contact.rotor_hz, 1),
                           contact.rf_link, round(contact.distance, 1), spectrum, contact.kind)

    def generate_dataset(self, count: int = 10) -> List[SignalEvent]:
        return [self.make_signal_event(self.spawn()) for _ in range(count)]


class Database:
    COLUMNS = {
        "events": "time, user, message",
        "detections": "time, contact_id, classification, distance",
        "alerts": "time, contact_id, distance, action",
        "signals": "event_id, time, contact_id, frequency_mhz, power_dbm, rotor_hz, rf_link, distance, classification",
        "notifications": "id, time, event_id, priority, category, message, is_read",
    }

    def __init__(self, path: str = "kalkan.db"):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, hash BLOB, role TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS events(time TEXT, user TEXT, message TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS detections(time TEXT, contact_id INTEGER, classification TEXT, distance REAL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS alerts(time TEXT, contact_id INTEGER, distance REAL, action TEXT)")
        self.db.execute("""CREATE TABLE IF NOT EXISTS signals(
            event_id TEXT PRIMARY KEY, time TEXT, contact_id INTEGER, frequency_mhz REAL,
            power_dbm REAL, rotor_hz REAL, rf_link INTEGER, distance REAL, classification TEXT)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS notifications(
            id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT, event_id TEXT,
            priority TEXT, category TEXT, message TEXT, is_read INTEGER DEFAULT 0)""")
        if not self.db.execute("SELECT 1 FROM users").fetchone():
            self.add_user("admin", "admin123", "admin")
            self.add_user("guard", "guard123", "guard")

    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)

    def add_user(self, name: str, password: str, role: str):
        if not name or len(password) < 6 or role not in ("admin", "guard"):
            raise ValueError("Need a name, a 6+ character password and role admin/guard")
        salt = os.urandom(16)
        with self.db:
            self.db.execute("INSERT INTO users VALUES(?,?,?,?)",
                            (name, salt, self._hash(password, salt), role))

    def login(self, name: str, password: str) -> Optional[str]:
        row = self.db.execute("SELECT salt, hash, role FROM users WHERE name=?", (name,)).fetchone()
        if row and hmac.compare_digest(row[1], self._hash(password, row[0])):
            return row[2]
        return None

    def log(self, user: str, message: str):
        with self.db:
            self.db.execute("INSERT INTO events VALUES(?,?,?)",
                            (time.strftime("%Y-%m-%d %H:%M:%S"), user, message))

    def events(self, limit: int = 50):
        return self.db.execute("SELECT * FROM events ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()

    def record_detection(self, contact_id: int, classification: str, distance: float):
        with self.db:
            self.db.execute("INSERT INTO detections VALUES(?,?,?,?)",
                            (time.strftime("%Y-%m-%d %H:%M:%S"), contact_id, classification, round(distance, 1)))

    def record_alert(self, contact_id: int, distance: float, action: str):
        with self.db:
            self.db.execute("INSERT INTO alerts VALUES(?,?,?,?)",
                            (time.strftime("%Y-%m-%d %H:%M:%S"), contact_id, round(distance, 1), action))

    def record_signal(self, event: SignalEvent, classification: str):
        with self.db:
            self.db.execute("""INSERT OR REPLACE INTO signals
                (event_id, time, contact_id, frequency_mhz, power_dbm, rotor_hz, rf_link, distance, classification)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (event.event_id, event.timestamp, event.contact_id, event.frequency_mhz,
                 event.power_dbm, event.rotor_hz, int(event.rf_link), event.distance, classification))

    def add_notification(self, event_id: str, priority: str, category: str, message: str):
        with self.db:
            self.db.execute("""INSERT INTO notifications
                (time, event_id, priority, category, message, is_read) VALUES (?,?,?,?,?,0)""",
                (time.strftime("%Y-%m-%d %H:%M:%S"), event_id, priority, category, message))

    def get_notifications(self, priority: Optional[str] = None, unread_only: bool = False, limit: int = 100):
        clauses, params = [], []
        if priority and priority != "ALL":
            clauses.append("priority = ?")
            params.append(priority)
        if unread_only:
            clauses.append("is_read = 0")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        return self.db.execute(
            f"SELECT id, time, event_id, priority, category, message, is_read FROM notifications {where} ORDER BY id DESC LIMIT ?",
            params).fetchall()

    def mark_notification_read(self, notification_id: int):
        with self.db:
            self.db.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))

    def mark_all_notifications_read(self):
        with self.db:
            self.db.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")

    def history(self, table: str, limit: int = 200):
        columns = self.COLUMNS[table]
        rows = self.db.execute(f"SELECT {columns} FROM {table} ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
        return columns.split(", "), rows

    def stats(self):
        one = lambda sql: self.db.execute(sql).fetchone()[0]
        alerts = one("SELECT COUNT(*) FROM alerts WHERE action='alert'")
        jams = one("SELECT COUNT(*) FROM alerts WHERE action='jam'")
        average = one("SELECT AVG(distance) FROM alerts WHERE action='alert'")
        closest = one("SELECT MIN(distance) FROM alerts WHERE action='alert'")
        unread = one("SELECT COUNT(*) FROM notifications WHERE is_read=0")
        return {
            "Total detections": one("SELECT COUNT(*) FROM detections"),
            "Drones detected": one("SELECT COUNT(*) FROM detections WHERE classification='drone'"),
            "Birds detected": one("SELECT COUNT(*) FROM detections WHERE classification='bird'"),
            "Signals recorded": one("SELECT COUNT(*) FROM signals"),
            "Safe-zone alerts": alerts,
            "Jams (simulated)": jams,
            "Jam rate": f"{jams / alerts:.0%}" if alerts else "n/a",
            "Average alert distance (m)": round(average, 1) if average is not None else "n/a",
            "Closest alert (m)": closest if closest is not None else "n/a",
            "Total notifications": one("SELECT COUNT(*) FROM notifications"),
            "Unread notifications": unread,
        }

    def export_csv(self, path: str, table: str) -> int:
        header, rows = self.history(table, -1)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        return len(rows)
