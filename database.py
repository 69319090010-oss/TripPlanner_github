"""
database.py - ชั้นจัดการฐานข้อมูล SQLite ของ TripPlanner

ไฟล์นี้รับผิดชอบการสร้างตารางและการเพิ่ม / แก้ไข / ลบ / อ่านข้อมูลทั้งหมด
ส่วนการตรวจสอบข้อมูลและการคำนวณอยู่ใน app.py
"""
import os
import sqlite3
from contextlib import closing

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# เปลี่ยนตำแหน่งไฟล์ฐานข้อมูลได้ด้วยตัวแปรแวดล้อม TRIPPLANNER_DB (ใช้ตอนทดสอบ)
DB_PATH = os.environ.get("TRIPPLANNER_DB", os.path.join(BASE_DIR, "data", "tripplanner.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    destination TEXT    NOT NULL,
    start_date  TEXT    NOT NULL,
    end_date    TEXT    NOT NULL,
    budget      REAL    NOT NULL DEFAULT 0 CHECK (budget >= 0),
    notes       TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS places (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id     INTEGER REFERENCES trips(id) ON DELETE SET NULL,
    name        TEXT    NOT NULL,
    province    TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    est_cost    REAL    NOT NULL DEFAULT 0 CHECK (est_cost >= 0),
    map_url     TEXT    NOT NULL DEFAULT '',
    lat         REAL,
    lng         REAL,
    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS itinerary (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id     INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    day_date    TEXT    NOT NULL,
    time        TEXT    NOT NULL,
    place_id    INTEGER REFERENCES places(id) ON DELETE SET NULL,
    place_name  TEXT    NOT NULL,
    activity    TEXT    NOT NULL DEFAULT '',
    est_cost    REAL    NOT NULL DEFAULT 0 CHECK (est_cost >= 0)
);

CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    category     TEXT    NOT NULL,
    amount       REAL    NOT NULL CHECK (amount >= 0),
    expense_date TEXT    NOT NULL,
    description  TEXT    NOT NULL DEFAULT '',
    created_at   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_itinerary_trip ON itinerary(trip_id, day_date, time);
CREATE INDEX IF NOT EXISTS idx_expenses_trip  ON expenses(trip_id, expense_date);
"""


def get_conn():
    """เปิดการเชื่อมต่อ SQLite (เปิดใช้ foreign key ทุกครั้ง)"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """สร้างตารางทั้งหมด (ถ้ายังไม่มี) - เรียกซ้ำได้ปลอดภัย ข้อมูลเดิมไม่หาย"""
    with closing(get_conn()) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


# ---------- ฟังก์ชันพื้นฐาน ----------
def _rows(sql, params=()):
    with closing(get_conn()) as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def _one(sql, params=()):
    with closing(get_conn()) as conn:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None


def _exec(sql, params=()):
    with closing(get_conn()) as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def count_rows(table):
    allowed = {"trips", "places", "itinerary", "expenses"}
    if table not in allowed:
        raise ValueError("ชื่อตารางไม่ถูกต้อง")
    return _one(f"SELECT COUNT(*) AS n FROM {table}")["n"]


# ---------- ทริป ----------
def list_trips():
    return _rows("SELECT * FROM trips ORDER BY start_date DESC, id DESC")


def get_trip(trip_id):
    if trip_id is None:
        return None
    return _one("SELECT * FROM trips WHERE id = ?", (trip_id,))


def insert_trip(d):
    return _exec(
        "INSERT INTO trips (name, destination, start_date, end_date, budget, notes) "
        "VALUES (:name, :destination, :start_date, :end_date, :budget, :notes)", d)


def update_trip(trip_id, d):
    _exec(
        "UPDATE trips SET name=:name, destination=:destination, start_date=:start_date, "
        "end_date=:end_date, budget=:budget, notes=:notes WHERE id=:id", {**d, "id": trip_id})


def delete_trip(trip_id):
    _exec("DELETE FROM trips WHERE id = ?", (trip_id,))


# ---------- สถานที่ท่องเที่ยว ----------
def list_places(trip_id=None):
    sql = ("SELECT p.*, t.name AS trip_name FROM places p "
           "LEFT JOIN trips t ON t.id = p.trip_id ")
    params = ()
    if trip_id is not None:
        sql += "WHERE p.trip_id = ? "
        params = (trip_id,)
    sql += "ORDER BY p.id DESC"
    return _rows(sql, params)


def get_place(place_id):
    if place_id is None:
        return None
    return _one("SELECT * FROM places WHERE id = ?", (place_id,))


def insert_place(d):
    return _exec(
        "INSERT INTO places (trip_id, name, province, description, est_cost, map_url, lat, lng) "
        "VALUES (:trip_id, :name, :province, :description, :est_cost, :map_url, :lat, :lng)", d)


def update_place(place_id, d):
    _exec(
        "UPDATE places SET trip_id=:trip_id, name=:name, province=:province, "
        "description=:description, est_cost=:est_cost, map_url=:map_url, lat=:lat, lng=:lng "
        "WHERE id=:id", {**d, "id": place_id})


def delete_place(place_id):
    _exec("DELETE FROM places WHERE id = ?", (place_id,))


# ---------- ตารางกำหนดการ ----------
def list_itinerary(trip_id):
    return _rows(
        "SELECT * FROM itinerary WHERE trip_id = ? ORDER BY day_date, time, id", (trip_id,))


def get_itinerary_item(item_id):
    return _one("SELECT * FROM itinerary WHERE id = ?", (item_id,))


def insert_itinerary(d):
    return _exec(
        "INSERT INTO itinerary (trip_id, day_date, time, place_id, place_name, activity, est_cost) "
        "VALUES (:trip_id, :day_date, :time, :place_id, :place_name, :activity, :est_cost)", d)


def update_itinerary(item_id, d):
    _exec(
        "UPDATE itinerary SET trip_id=:trip_id, day_date=:day_date, time=:time, place_id=:place_id, "
        "place_name=:place_name, activity=:activity, est_cost=:est_cost WHERE id=:id",
        {**d, "id": item_id})


def delete_itinerary(item_id):
    _exec("DELETE FROM itinerary WHERE id = ?", (item_id,))


def count_itinerary_outside(trip_id, start_date, end_date):
    """นับรายการกำหนดการที่อยู่นอกช่วงวันที่ของทริป"""
    return _one(
        "SELECT COUNT(*) AS n FROM itinerary WHERE trip_id = ? AND (day_date < ? OR day_date > ?)",
        (trip_id, start_date, end_date))["n"]


# ---------- รายจ่าย ----------
def list_expenses(trip_id=None):
    sql = ("SELECT e.*, t.name AS trip_name FROM expenses e "
           "JOIN trips t ON t.id = e.trip_id ")
    params = ()
    if trip_id is not None:
        sql += "WHERE e.trip_id = ? "
        params = (trip_id,)
    sql += "ORDER BY e.expense_date DESC, e.id DESC"
    return _rows(sql, params)


def get_expense(expense_id):
    return _one("SELECT * FROM expenses WHERE id = ?", (expense_id,))


def insert_expense(d):
    return _exec(
        "INSERT INTO expenses (trip_id, category, amount, expense_date, description) "
        "VALUES (:trip_id, :category, :amount, :expense_date, :description)", d)


def update_expense(expense_id, d):
    _exec(
        "UPDATE expenses SET trip_id=:trip_id, category=:category, amount=:amount, "
        "expense_date=:expense_date, description=:description WHERE id=:id",
        {**d, "id": expense_id})


def delete_expense(expense_id):
    _exec("DELETE FROM expenses WHERE id = ?", (expense_id,))
