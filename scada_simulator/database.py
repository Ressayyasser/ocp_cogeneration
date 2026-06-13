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
        
        -- High Pressure (Admission)
        adm_debit REAL, adm_temp REAL, adm_pression REAL,
        
        -- Medium Pressure (Soutirage)
        sout_debit REAL, sout_pression REAL,
        
        -- External / Extraction
        ext_debit REAL, ext_pression REAL,
        
        -- Low Pressure (Basse Pression)
        bp_pression REAL, bp_debit REAL,
        
        -- Performance & Energy
        puissance_mw REAL, rendement REAL,
        
        -- Mechanical & Vibrations
        vitesse REAL, vib1 REAL, vib2 REAL, dd3 REAL,
        
        -- Lubrication Oil System
        oil_pression REAL, oil_temp REAL,
        
        -- Electrical Parameters
        cos_phi REAL, p_active REAL, p_reactive REAL, tension REAL,
        
        -- Actuators & Targets
        posit_hp REAL, posit_bp REAL, vap_inlet REAL,
        
        -- Condenser Loop
        cond_temp REAL, cond_eau REAL, level_pct REAL,
        
        anomaly_flag INTEGER,
        FOREIGN KEY(simulation_id) REFERENCES simulations(simulation_id)
    );
    ''')
    conn.commit()
    conn.close()