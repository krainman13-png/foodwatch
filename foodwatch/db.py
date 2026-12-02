
import sqlite3, hashlib, re, time, json

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT, channel TEXT, url TEXT, text TEXT, published_at TEXT,
    fetched_at REAL, dedup_key TEXT UNIQUE,
    is_food_safety INTEGER, region TEXT, product TEXT,
    hazard TEXT, substance TEXT, entity TEXT, severity INTEGER,
    alerted INTEGER DEFAULT 0, raw_json TEXT
);
CREATE TABLE IF NOT EXISTS digest_log (day TEXT PRIMARY KEY, sent_at REAL);
"""

def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(items)")}
    if "substance" not in cols:
        con.execute("ALTER TABLE items ADD COLUMN substance TEXT")
        con.commit()
    return con

def norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip().lower()

def make_dedup_key(url: str, text: str) -> str:
    base = url if url else norm(text)[:300]
    return hashlib.sha256(norm(base).encode()).hexdigest()

def save_item(con, item: dict) -> bool:
    item["dedup_key"] = make_dedup_key(item.get("url"), item.get("text", ""))
    item["fetched_at"] = time.time()
    cols = ",".join(item)
    q = ",".join("?" * len(item))
    try:
        cur = con.execute(f"INSERT OR IGNORE INTO items ({cols}) VALUES ({q})",
                          [item[c] for c in item])
        con.commit()
        return cur.rowcount == 1
    except sqlite3.IntegrityError:
        return False

def items_for_digest(con, since_ts: float):
    return con.execute(
        "SELECT id, source, channel, url, text, severity, region, product, hazard, alerted "
        "FROM items WHERE fetched_at > ? AND severity >= 3 "
        "ORDER BY severity DESC, fetched_at DESC", (since_ts,)).fetchall()

def substance_for(con, item_id: int):
    row = con.execute("SELECT substance FROM items WHERE id=?", (item_id,)).fetchone()
    return row[0] if row else None

def save_raw_class(con, item_id: int, parsed: dict):
    con.execute(
        "UPDATE items SET is_food_safety=?, region=?, product=?, hazard=?, substance=?, entity=?, severity=?, raw_json=? WHERE id=?",
        (int(parsed.get("is_food_safety", False)), parsed.get("region"), parsed.get("product"),
         parsed.get("hazard"), parsed.get("substance"), parsed.get("entity"),
         parsed.get("severity"), json_dumps(parsed), item_id))
    con.commit()

def json_dumps(d):
    return json.dumps(d, ensure_ascii=False)

def mark_alerted(con, item_id: int):
    con.execute("UPDATE items SET alerted=1 WHERE id=?", (item_id,))
    con.commit()
