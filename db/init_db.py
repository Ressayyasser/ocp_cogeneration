"""
Initialize the SQLite database for real-time GTA signals.
Excel stays untouched as the historical source.
"""
import sqlite3
import os

SQLITE_PATH = os.environ.get("SQLITE_PATH", "data/gta_realtime.db")


def init_db():
    os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)
    conn = sqlite3.connect(SQLITE_PATH)
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS signals_realtime (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   REAL    NOT NULL,
            gta_id      TEXT    NOT NULL,
            adm_debit   REAL,
            adm_temp    REAL,
            adm_pression REAL,
            sout_debit  REAL,
            sout_pression REAL,
            ext_debit   REAL,
            ext_pression REAL,
            energie_mwh REAL,
            rendement   REAL,
            scenario_type TEXT DEFAULT 'NORMAL',
            alarm_trip  INTEGER DEFAULT 0,
            alarm_overtemp INTEGER DEFAULT 0,
            alarm_pressure INTEGER DEFAULT 0
        )
    """)

    c.execute("""
        CREATE INDEX IF NOT EXISTS idx_gta_ts
        ON signals_realtime (gta_id, timestamp DESC)
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS scenarios (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            nom         TEXT NOT NULL,
            description TEXT,
            gta_id      TEXT NOT NULL,
            scenario_type TEXT NOT NULL,
            duration_s  INTEGER,
            start_time  REAL,
            end_time    REAL,
            actif       INTEGER DEFAULT 1
        )
    """)

    conn.commit()
    conn.close()
    print(f"[DB] SQLite initialized at {SQLITE_PATH}")


if __name__ == "__main__":
    init_db()