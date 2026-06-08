"""
SQLite database helpers for async FastAPI endpoints.
"""
import sqlite3
import time
import os
from typing import List, Dict, Any, Optional

SQLITE_PATH = os.environ.get("SQLITE_PATH", "data/gta_realtime.db")


def _conn():
    conn = sqlite3.connect(SQLITE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_latest_signals(gta_id: str, limit: int = 60) -> List[Dict]:
    conn = _conn()
    try:
        cur = conn.execute(
            """SELECT * FROM signals_realtime
               WHERE gta_id = ?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (gta_id, limit),
        )
        rows = [dict(r) for r in cur.fetchall()]
        return list(reversed(rows))  # chronological order
    finally:
        conn.close()


def get_scenario_signals(scenario_id: int) -> List[Dict]:
    conn = _conn()
    try:
        # get scenario time window + gta_id
        scen = conn.execute(
            "SELECT * FROM scenarios WHERE id = ?", (scenario_id,)
        ).fetchone()
        if not scen:
            return []
        cur = conn.execute(
            """SELECT * FROM signals_realtime
               WHERE gta_id = ? AND timestamp BETWEEN ? AND ?
               ORDER BY timestamp ASC""",
            (scen["gta_id"], scen["start_time"], scen["end_time"] or time.time()),
        )
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def list_scenarios(active_only: bool = False) -> List[Dict]:
    conn = _conn()
    try:
        q = "SELECT * FROM scenarios"
        if active_only:
            q += " WHERE actif = 1"
        q += " ORDER BY start_time DESC"
        return [dict(r) for r in conn.execute(q).fetchall()]
    finally:
        conn.close()


def create_scenario(nom: str, gta_id: str, scenario_type: str,
                    duration_s: int, description: str = "") -> int:
    conn = _conn()
    try:
        cur = conn.execute(
            """INSERT INTO scenarios (nom, description, gta_id, scenario_type,
               duration_s, start_time, actif)
               VALUES (?, ?, ?, ?, ?, ?, 1)""",
            (nom, description, gta_id, scenario_type, duration_s, time.time()),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def close_scenario(scenario_id: int):
    conn = _conn()
    try:
        conn.execute(
            "UPDATE scenarios SET actif=0, end_time=? WHERE id=?",
            (time.time(), scenario_id),
        )
        conn.commit()
    finally:
        conn.close()


def insert_signal(row: Dict):
    conn = _conn()
    try:
        conn.execute(
            """INSERT INTO signals_realtime
               (timestamp, gta_id, adm_debit, adm_temp, adm_pression,
                sout_debit, sout_pression, ext_debit, ext_pression,
                energie_mwh, rendement, scenario_type,
                alarm_trip, alarm_overtemp, alarm_pressure)
               VALUES (:timestamp,:gta_id,:adm_debit,:adm_temp,:adm_pression,
                       :sout_debit,:sout_pression,:ext_debit,:ext_pression,
                       :energie_mwh,:rendement,:scenario_type,
                       :alarm_trip,:alarm_overtemp,:alarm_pressure)""",
            row,
        )
        conn.commit()
    finally:
        conn.close()


def purge_old_data(days: int = 7):
    """Keep only last N days of 1Hz data."""
    cutoff = time.time() - days * 86400
    conn = _conn()
    try:
        conn.execute(
            "DELETE FROM signals_realtime WHERE timestamp < ?", (cutoff,)
        )
        conn.commit()
    finally:
        conn.close()