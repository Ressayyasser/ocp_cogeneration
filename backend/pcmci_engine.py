import numpy as np
import pandas as pd
from typing import Dict, Any
from tigramite import data_processing as pp
from tigramite.pcmci import PCMCI
from tigramite.independence_tests.parcorr import ParCorr
from statsmodels.tsa.stattools import grangercausalitytests


def run_pcmci_analysis(data: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyse de causalité temporelle PCMCI.
    Utilise tigramite si disponible, sinon fallback Granger statsmodels.
    """
    # Variables clés pour PCMCI
    vars_of_interest = [
        'gta1_adm_debit', 'gta1_energie_mwh', 'gta1_rendement_moy',
        'gta3_adm_debit', 'gta3_energie_mwh', 'gta3_rendement_moy',
        'prod_total_mwh', 'vapeur_hp_adm', 'vapeur_mp_soutir'
    ]
    
    available_vars = [v for v in vars_of_interest if v in data.columns]
    df_vars = data[available_vars].dropna()
    
    if len(df_vars) < 5:
        return {"error": "Données insuffisantes", "links": []}
    
    try:
        return _run_tigramite(df_vars, available_vars)
    except ImportError:
        return _run_granger_fallback(df_vars, available_vars)


def _run_tigramite(df: pd.DataFrame, var_names: list) -> Dict[str, Any]:
    """PCMCI via tigramite."""
    
    
    data_array = df.values.astype(float)
    # Normalisation
    data_array = (data_array - data_array.mean(axis=0)) / (data_array.std(axis=0) + 1e-8)
    
    dataframe = pp.DataFrame(data_array, var_names=var_names)
    parcorr = ParCorr(significance='analytic')
    pcmci = PCMCI(dataframe=dataframe, cond_ind_test=parcorr, verbosity=0)
    
    results = pcmci.run_pcmci(tau_max=3, pc_alpha=0.1)
    
    links = []
    p_matrix = results['p_matrix']
    val_matrix = results['val_matrix']
    
    n_vars = len(var_names)
    for i in range(n_vars):
        for j in range(n_vars):
            for tau in range(1, 4):
                p_val = float(p_matrix[i, j, tau])
                strength = float(val_matrix[i, j, tau])
                if p_val < 0.05:
                    links.append({
                        "source": var_names[i],
                        "target": var_names[j],
                        "lag": tau,
                        "p_value": round(p_val, 4),
                        "strength": round(strength, 4),
                        "significant": True
                    })
    
    return {
        "method": "PCMCI (tigramite)",
        "n_observations": len(df),
        "variables": var_names,
        "links": links,
        "alpha": 0.05
    }


def _run_granger_fallback(df: pd.DataFrame, var_names: list) -> Dict[str, Any]:
    """Causalité de Granger via statsmodels (fallback)."""
    
    links = []
    target_col = 'prod_total_mwh' if 'prod_total_mwh' in var_names else var_names[0]
    target_idx = var_names.index(target_col)
    
    for i, src in enumerate(var_names):
        if i == target_idx:
            continue
        try:
            test_data = df[[src, target_col]].dropna()
            if len(test_data) < 10:
                continue
            results = grangercausalitytests(test_data, maxlag=3, verbose=False)
            for lag, res in results.items():
                p_val = res[0]['ssr_ftest'][1]
                if p_val < 0.05:
                    links.append({
                        "source": src,
                        "target": target_col,
                        "lag": lag,
                        "p_value": round(float(p_val), 4),
                        "strength": round(1 - float(p_val), 4),
                        "significant": True
                    })
        except Exception:
            continue
    
    return {
        "method": "Granger Causality (fallback)",
        "n_observations": len(df),
        "variables": var_names,
        "links": links,
        "alpha": 0.05
    }


def compute_e_value(rr: float) -> float:
    """E-value de VanderWeele pour robustesse causale."""
    if rr <= 1:
        return 1.0
    return float(rr + np.sqrt(rr * (rr - 1)))