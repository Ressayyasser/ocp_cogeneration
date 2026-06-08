import pandas as pd
import numpy as np
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/ -> project root
DATA_PATH = BASE_DIR / "data" / "GTA_Donnees_Completes_2025FINAL.xlsx"

def load_monthly_data() -> pd.DataFrame:
    """Charge et nettoie les données mensuelles GTA."""
    df = pd.read_excel(DATA_PATH, sheet_name="Données Mensuelles", header=None)
    
    # Reconstruction manuelle des colonnes depuis la structure du fichier
    # Row 0: GTA 1, GTA 2, GTA 3 (headers de groupe)
    # Row 1: Admission, Soutirage MP, Extraction BP, Electricité, Rendement
    # Row 2: Débit, T°, P, H (sous-colonnes)
    # Row 3+: données mensuelles
    
    months = []
    data_rows = []
    
    for idx in range(3, len(df)):
        row = df.iloc[idx]
        mois = row.iloc[0]
        if pd.isna(mois):
            continue
        
        record = {
            'mois': str(mois),
            # GTA1
            'gta1_adm_debit': _safe_float(row.iloc[1]),
            'gta1_adm_temp': _safe_float(row.iloc[2]),
            'gta1_adm_pression': _safe_float(row.iloc[3]),
            'gta1_adm_enthalpy': _safe_float(row.iloc[4]),
            'gta1_sout_debit': _safe_float(row.iloc[5]),
            'gta1_sout_temp': _safe_float(row.iloc[6]),
            'gta1_sout_pression': _safe_float(row.iloc[7]),
            'gta1_sout_enthalpy': _safe_float(row.iloc[8]),
            'gta1_ext_debit': _safe_float(row.iloc[9]),
            'gta1_ext_temp': _safe_float(row.iloc[10]),
            'gta1_ext_pression': _safe_float(row.iloc[11]),
            'gta1_ext_enthalpy': _safe_float(row.iloc[12]),
            'gta1_energie_mwh': _safe_float(row.iloc[13]),
            'gta1_puissance_mw': _safe_float(row.iloc[14]),
            'gta1_rendement_moy': _safe_float(row.iloc[15]),
            'gta1_rendement_min': _safe_float(row.iloc[16]),
            'gta1_rendement_max': _safe_float(row.iloc[17]),
            'gta1_rendement_std': _safe_float(row.iloc[18]),
            # GTA2
            'gta2_adm_debit': _safe_float(row.iloc[19]),
            'gta2_energie_mwh': _safe_float(row.iloc[31]),
            'gta2_rendement_moy': _safe_float(row.iloc[33]),
            # GTA3
            'gta3_adm_debit': _safe_float(row.iloc[37]),
            'gta3_adm_temp': _safe_float(row.iloc[38]),
            'gta3_adm_pression': _safe_float(row.iloc[39]),
            'gta3_sout_debit': _safe_float(row.iloc[41]),
            'gta3_ext_debit': _safe_float(row.iloc[45]),
            'gta3_energie_mwh': _safe_float(row.iloc[49]),
            'gta3_puissance_mw': _safe_float(row.iloc[50]),
            'gta3_rendement_moy': _safe_float(row.iloc[51]),
            'gta3_rendement_min': _safe_float(row.iloc[52]),
            'gta3_rendement_max': _safe_float(row.iloc[53]),
            'gta3_rendement_std': _safe_float(row.iloc[54]),
            'nb_jours': _safe_float(row.iloc[55]),
        }
        
        # Variables dérivées
        record['prod_total_mwh'] = (
            (record['gta1_energie_mwh'] or 0) +
            (record['gta2_energie_mwh'] or 0) +
            (record['gta3_energie_mwh'] or 0)
        )
        record['vapeur_hp_adm'] = (
            (record['gta1_adm_debit'] or 0) +
            (record['gta3_adm_debit'] or 0)
        )
        record['vapeur_mp_soutir'] = (
            (record['gta1_sout_debit'] or 0) +
            (record['gta3_sout_debit'] or 0)
        )
        
        data_rows.append(record)
    
    df_clean = pd.DataFrame(data_rows)
    df_clean = df_clean.fillna(0)
    return df_clean


def load_daily_gta1() -> pd.DataFrame:
    df = pd.read_excel(DATA_PATH, sheet_name="Journalier GTA1", header=None)
    return _parse_daily_sheet(df, "GTA1")


def load_daily_gta3() -> pd.DataFrame:
    df = pd.read_excel(DATA_PATH, sheet_name="Journalier GTA3", header=None)
    return _parse_daily_sheet(df, "GTA3")


def load_daily_gta2() -> pd.DataFrame:
    df = pd.read_excel(DATA_PATH, sheet_name="Journalier GTA2 (Sept-Déc)", header=None)
    return _parse_daily_sheet(df, "GTA2")


def _parse_daily_sheet(df: pd.DataFrame, gta_name: str) -> pd.DataFrame:
    records = []
    for idx in range(1, len(df)):
        row = df.iloc[idx]
        date_val = row.iloc[0]
        if pd.isna(date_val):
            continue
        try:
            date_parsed = pd.to_datetime(date_val)
        except:
            continue
        
        records.append({
            'date': date_parsed,
            'gta': gta_name,
            'adm_debit': _safe_float(row.iloc[1]),
            'adm_temp': _safe_float(row.iloc[2]),
            'adm_pression': _safe_float(row.iloc[3]),
            'adm_enthalpy': _safe_float(row.iloc[4]),
            'sout_debit': _safe_float(row.iloc[5]),
            'sout_temp': _safe_float(row.iloc[6]),
            'sout_pression': _safe_float(row.iloc[7]),
            'sout_enthalpy': _safe_float(row.iloc[8]),
            'ext_debit': _safe_float(row.iloc[9]),
            'ext_temp': _safe_float(row.iloc[10]),
            'ext_pression': _safe_float(row.iloc[11]),
            'ext_enthalpy': _safe_float(row.iloc[12]),
            'energie_mwh': _safe_float(row.iloc[13]),
            'rendement': _safe_float(row.iloc[14]),
        })
    
    df_out = pd.DataFrame(records)
    df_out = df_out.fillna(0)
    return df_out


def _safe_float(val):
    try:
        f = float(val)
        return None if np.isnan(f) else f
    except:
        return None