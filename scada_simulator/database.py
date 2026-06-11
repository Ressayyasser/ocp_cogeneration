import sqlite3
import json
from datetime import datetime

DB_PATH = "../db/ocp_cogeneration.db"   # Points to main app DB

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS simulations (
        simulation_id TEXT PRIMARY KEY,
        scenario_type TEXT,
        base_params TEXT,
        start_time TEXT,
        status TEXT
    );

    CREATE TABLE IF NOT EXISTS simulation_data (
        id INTEGER PRIMARY KEY,
        simulation_id TEXT,
        timestamp TEXT,
        gta_type TEXT,
        debit_adm REAL, t_adm REAL, p_adm REAL,
        debit_sout REAL, t_sout REAL, p_sout REAL,
        energie_mwh REAL, rendement REAL,
        anomaly_flag INTEGER,
        FOREIGN KEY(simulation_id) REFERENCES simulations(simulation_id)
    );
    ''')
    conn.commit()
    conn.close()