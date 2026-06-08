import numpy as np
import pandas as pd
from typing import Dict, Any, List
from constants import ACTIONS


def explain_recommendation(
    prod_total: float,
    rendement: float,
    vapeur_hp: float,
    anomalie_score: float,
    action_index: int
) -> Dict[str, Any]:
    """
    Explication SHAP simplifiée de la recommandation RL.
    Calcule la contribution de chaque variable d'état.
    """
    features = {
        "prod_total_mwh": prod_total,
        "rendement_moyen_%": rendement,
        "vapeur_hp_admission_t_h": vapeur_hp,
        "score_anomalie": anomalie_score
    }
    
    # Valeurs de référence (baseline)
    baseline = {
        "prod_total_mwh": 750.0,
        "rendement_moyen_%": 43.0,
        "vapeur_hp_admission_t_h": 200.0,
        "score_anomalie": 0.0
    }
    
    # Contributions SHAP approchées par différences
    contributions = {}
    total_deviation = 0
    
    weights = {
        "prod_total_mwh": 0.40,
        "rendement_moyen_%": 0.30,
        "vapeur_hp_admission_t_h": 0.20,
        "score_anomalie": 0.10
    }
    
    for feat, val in features.items():
        base = baseline[feat]
        deviation = (val - base) / max(abs(base), 1e-6)
        contribution = deviation * weights[feat] * 100
        contributions[feat] = round(float(contribution), 2)
        total_deviation += abs(contribution)
    
    # Normaliser pour que la somme soit 100%
    if total_deviation > 0:
        contributions_pct = {
            k: round(abs(v) / total_deviation * 100, 1)
            for k, v in contributions.items()
        }
    else:
        contributions_pct = {k: 25.0 for k in contributions}
    
    # Top 3 facteurs
    sorted_factors = sorted(
        contributions_pct.items(),
        key=lambda x: x[1],
        reverse=True
    )[:3]
    
    # Explication en langage naturel
    explanations = _generate_natural_language(
        features, contributions, action_index
    )
    
    return {
        "action_index": action_index,
        "shap_values": contributions,
        "shap_percentages": contributions_pct,
        "top_3_factors": sorted_factors,
        "natural_language_explanation": explanations,
        "features": features
    }


def _generate_natural_language(
    features: Dict,
    contributions: Dict,
    action_index: int
) -> List[str]:
    """Génère des explications en français."""
    action_name = ACTIONS[action_index] if action_index < len(ACTIONS) else "Action inconnue"
    
    explanations = [f"🎯 Action recommandée : **{action_name}**"]
    
    prod = features.get("prod_total_mwh", 0)
    rend = features.get("rendement_moyen_%", 0)
    vap = features.get("vapeur_hp_admission_t_h", 0)
    anom = features.get("score_anomalie", 0)
    
    if prod < 700:
        explanations.append(f"⚡ Production totale faible ({prod:.0f} MWh) — en dessous de l'objectif 700 MWh")
    if rend < 40:
        explanations.append(f"📉 Rendement dégradé ({rend:.1f}%) — seuil critique < 40%")
    if anom < -0.1:
        explanations.append(f"🚨 Anomalie détectée (score: {anom:.3f}) — intervention requise")
    if vap > 350:
        explanations.append(f"💨 Débit vapeur HP élevé ({vap:.0f} t/h) — potentiel d'optimisation")
    
    return explanations