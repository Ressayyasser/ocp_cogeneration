import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from typing import Dict, Any, List


def detect_anomalies(data: pd.DataFrame) -> Dict[str, Any]:
    """Isolation Forest sur données GTA."""
    features = [
        'gta1_adm_debit', 'gta1_rendement_moy', 'gta1_energie_mwh',
        'gta3_adm_debit', 'gta3_rendement_moy', 'gta3_energie_mwh',
        'prod_total_mwh'
    ]
    available = [f for f in features if f in data.columns]
    df_feat = data[available].fillna(0)
    
    if len(df_feat) < 5:
        return {"anomalies": [], "scores": []}
    
    clf = IsolationForest(contamination=0.1, random_state=42, n_estimators=100)
    scores = clf.fit_predict(df_feat)
    anomaly_scores = clf.score_samples(df_feat)
    
    anomalies = []
    for idx, (score, anom_score) in enumerate(zip(scores, anomaly_scores)):
        if score == -1:
            month = data.iloc[idx].get('mois', str(idx)) if 'mois' in data.columns else str(idx)
            anomalies.append({
                "index": int(idx),
                "mois": str(month),
                "score": round(float(anom_score), 4),
                "severity": "HIGH" if anom_score < -0.15 else "MEDIUM",
                "features": {
                    feat: round(float(data.iloc[idx][feat]), 3)
                    for feat in available
                }
            })
    
    return {
        "anomalies": anomalies,
        "scores": [round(float(s), 4) for s in anomaly_scores],
        "n_anomalies": len(anomalies),
        "contamination": 0.1
    }


def cusum_detection(series: List[float], k: float = 0.5, h: float = 5.0) -> Dict[str, Any]:
    """Test CUSUM pour détection de rupture de tendance."""
    if len(series) < 3:
        return {"alerts": [], "cusum_pos": [], "cusum_neg": []}
    
    arr = np.array(series, dtype=float)
    mu0 = np.mean(arr[:max(3, len(arr)//3)])
    sigma = np.std(arr) + 1e-8
    
    cusum_pos = np.zeros(len(arr))
    cusum_neg = np.zeros(len(arr))
    alerts = []
    
    for i in range(1, len(arr)):
        cusum_pos[i] = max(0, cusum_pos[i-1] + (arr[i] - mu0) / sigma - k)
        cusum_neg[i] = max(0, cusum_neg[i-1] - (arr[i] - mu0) / sigma - k)
        
        if cusum_pos[i] > h or cusum_neg[i] > h:
            alerts.append({
                "index": i,
                "cusum_pos": round(float(cusum_pos[i]), 3),
                "cusum_neg": round(float(cusum_neg[i]), 3),
                "direction": "increase" if cusum_pos[i] > h else "decrease"
            })
    
    return {
        "alerts": alerts,
        "cusum_pos": [round(float(v), 3) for v in cusum_pos],
        "cusum_neg": [round(float(v), 3) for v in cusum_neg],
        "threshold": h,
        "baseline_mean": round(float(mu0), 3)
    }