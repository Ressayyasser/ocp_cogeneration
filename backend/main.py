from unittest import result

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import pandas as pd
import numpy as np
import time
import uvicorn
import logging
logger = logging.getLogger("uvicorn.error")

from data_loader import (
    load_monthly_data, load_daily_gta1, 
    load_daily_gta3, load_daily_gta2
)
from pcmci_engine import run_pcmci_analysis, compute_e_value
from anomaly_detector import detect_anomalies, cusum_detection
from rl_agent import (
    train_q_learning, get_recommendation, 
    train_ppo
)
from shap_explainer import explain_recommendation
from constants import ACTIONS

app = FastAPI(
    title="OCP Cogénération — Digital Twin API",
    description="API REST pour la détection proactive d'anomalies et l'optimisation RL de la centrale GTA",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache données
_data_cache = {}


def get_monthly_data() -> pd.DataFrame:
    if 'monthly' not in _data_cache:
        _data_cache['monthly'] = load_monthly_data()
    return _data_cache['monthly']


def get_daily_data(gta: str) -> pd.DataFrame:
    key = f'daily_{gta}'
    if key not in _data_cache:
        loaders = {'GTA1': load_daily_gta1, 'GTA3': load_daily_gta3, 'GTA2': load_daily_gta2}
        _data_cache[key] = loaders[gta]()
    return _data_cache[key]


# ─── Pydantic Models ──────────────────────────────────────────

class RecommendRequest(BaseModel):
    prod_total: float = 750.0
    rendement: float = 43.0
    vapeur_hp: float = 200.0
    anomalie_score: float = 0.0

class TrainRequest(BaseModel):
    episodes: int = 2000
    algorithm: str = "q_learning"  # "q_learning" | "ppo"

class CusumRequest(BaseModel):
    variable: str = "gta1_energie_mwh"
    threshold: float = 5.0


# ─── Endpoints ────────────────────────────────────────────────

@app.get("/")
def read_root():
    return {"status": "healthy", "message": "Welcome to the OCP Cogeneration API"}

@app.get("/health")
async def health():
    return {
        "status": "online",
        "service": "OCP GTA Digital Twin",
        "timestamp": time.time()
    }


@app.get("/data/monthly")
async def get_monthly():
    """Retourne les données mensuelles GTA nettoyées."""
    try:
        df = get_monthly_data()
        return {
            "data": df.to_dict(orient="records"),
            "n_rows": len(df),
            "columns": list(df.columns)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/data/daily/{gta}")
async def get_daily(gta: str):
    """Retourne les données journalières pour GTA1, GTA2 ou GTA3."""
    if gta not in ['GTA1', 'GTA2', 'GTA3']:
        raise HTTPException(status_code=400, detail="GTA doit être GTA1, GTA2 ou GTA3")
    try:
        df = get_daily_data(gta)
        df_out = df.copy()
        if 'date' in df_out.columns:
            df_out['date'] = df_out['date'].astype(str)
        return {
            "gta": gta,
            "data": df_out.to_dict(orient="records"),
            "n_rows": len(df_out)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/data/kpis")
async def get_kpis():
    """KPIs temps réel calculés depuis les données."""
    try:
        df = get_monthly_data()
        last = df.iloc[-1] if len(df) > 0 else {}
        
        return {
            "prod_total_mwh": round(float(last.get('prod_total_mwh', 0)), 1),
            "gta1_energie_mwh": round(float(last.get('gta1_energie_mwh', 0)), 1),
            "gta3_energie_mwh": round(float(last.get('gta3_energie_mwh', 0)), 1),
            "gta1_rendement": round(float(last.get('gta1_rendement_moy', 0)), 2),
            "gta3_rendement": round(float(last.get('gta3_rendement_moy', 0)), 2),
            "vapeur_hp_adm": round(float(last.get('vapeur_hp_adm', 0)), 1),
            "vapeur_mp_soutir": round(float(last.get('vapeur_mp_soutir', 0)), 1),
            "mois_actuel": str(last.get('mois', 'N/A')),
            "n_mois_disponibles": len(df)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/causal-graph")
async def get_causal_graph():
    """Analyse PCMCI + DAG causal temporel."""
    try:
        df = get_monthly_data()
        result = run_pcmci_analysis(df)
        
        # Ajouter E-values
        for link in result.get('links', []):
            rr = 1 + abs(link['strength']) * 3
            link['e_value'] = round(compute_e_value(rr), 3)
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/anomalies")
async def get_anomalies():
    """Détection d'anomalies Isolation Forest sur données mensuelles."""
    try:
        df = get_monthly_data()
        result = detect_anomalies(df)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/anomalies/cusum")
async def run_cusum(request: CusumRequest):
    """Test CUSUM causal sur une variable."""
    try:
        df = get_monthly_data()
        if request.variable not in df.columns:
            raise HTTPException(
                status_code=400,
                detail=f"Variable '{request.variable}' inconnue. Colonnes disponibles: {list(df.columns)}"
            )
        series = df[request.variable].fillna(0).tolist()
        result = cusum_detection(series, h=request.threshold)
        result['variable'] = request.variable
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/recommend")
async def recommend(request: RecommendRequest):
    """Recommandation RL pour un état donné."""
    try:
        result = get_recommendation(
            request.prod_total,
            request.rendement,
            request.vapeur_hp,
            request.anomalie_score
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




@app.get("/shap/{action_id}")
async def get_shap(
    action_id: int,
    prod_total: float = 750.0,
    rendement: float = 43.0,
    vapeur_hp: float = 200.0,
    anomalie_score: float = 0.0
):
    try:
        if action_id >= len(ACTIONS):
            raise HTTPException(status_code=400, detail="action_id invalide")

        result = explain_recommendation(
            prod_total, rendement, vapeur_hp, anomalie_score, action_id
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error in /shap/%s", action_id)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/train")
async def train_model(request: TrainRequest, background_tasks: BackgroundTasks):
    try:
        df = get_monthly_data()
        if request.algorithm == "ppo":
            result = train_ppo(df)
        else:
            result = train_q_learning(df, episodes=request.episodes)

        if result.get("status") == "error":
            logger.error("Training failed: %s", result.get("message"))
            raise HTTPException(status_code=500, detail=result.get("message", "Training failed"))

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error in /train")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/simulate")
async def simulate_what_if(request: RecommendRequest):
    """Simulation what-if : impact de l'état sur la récompense."""
    try:
        from rl_agent import _simulate_reward
        
        rec = get_recommendation(
            request.prod_total, request.rendement,
            request.vapeur_hp, request.anomalie_score
        )
        
        # Simuler toutes les actions
        all_rewards = []
        for i, action_name in enumerate(ACTIONS):
            reward = _simulate_reward(
                i,
                request.prod_total,
                request.rendement,
                request.anomalie_score
            )
            all_rewards.append({
                "action": action_name,
                "reward": round(float(reward), 3),
                "estimated_gain_mwh": round(abs(reward) * 10000, 0)
            })
        
        all_rewards.sort(key=lambda x: x['reward'], reverse=True)
        
        return {
            "current_state": request.dict(),
            "recommended": rec,
            "all_actions_ranked": all_rewards
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)