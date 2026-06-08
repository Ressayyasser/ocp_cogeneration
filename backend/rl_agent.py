import numpy as np
import pandas as pd
import json
from pathlib import Path
from typing import Dict, Any, List, Tuple
import gymnasium as gym
from stable_baselines3 import PPO
from stable_baselines3.common.env_util import make_vec_env
from constants import ACTIONS

N_ACTIONS = len(ACTIONS)
N_STATES = 256  # 4^4 états discrétisés

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
Q_TABLE_PATH = BASE_DIR / "q_table.npy"


PPO_PATH = BASE_DIR / "ppo_gta_model.zip"

def discretize_state(
    prod_total: float,
    rendement: float,
    vapeur_hp: float,
    anomalie_score: float
) -> int:
    """Discrétise l'état en 4 niveaux par variable → index 0..255."""
    def level(val, low, mid_low, mid_high):
        if val < low: return 0
        elif val < mid_low: return 1
        elif val < mid_high: return 2
        else: return 3
    
    s1 = level(prod_total, 500, 700, 900)
    s2 = level(rendement, 38, 42, 46)
    s3 = level(vapeur_hp, 100, 200, 300)
    s4 = 1 if anomalie_score < -0.1 else 0
    
    return s1 * 64 + s2 * 16 + s3 * 4 + s4


def load_q_table() -> np.ndarray:
    if Q_TABLE_PATH.exists():
        return np.load(str(Q_TABLE_PATH))
    return np.zeros((N_STATES, N_ACTIONS))


def save_q_table(q_table: np.ndarray):
    Q_TABLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.save(str(Q_TABLE_PATH), q_table)


def train_q_learning(data: pd.DataFrame, episodes: int = 2000) -> Dict[str, Any]:
    """Entraîne l'agent Q-Learning sur les données historiques."""
    q_table = np.zeros((N_STATES, N_ACTIONS))
    
    alpha = 0.1
    gamma = 0.95
    epsilon = 1.0
    eps_decay = 0.995
    
    rewards_history = []
    
    # Préparer les données
    prod_vals = data.get('prod_total_mwh', pd.Series([700])).fillna(700).values
    rend_vals = data.get('gta1_rendement_moy', pd.Series([42])).fillna(42).values
    vap_vals = data.get('vapeur_hp_adm', pd.Series([200])).fillna(200).values
    
    n_data = len(prod_vals)
    
    for ep in range(episodes):
        # Sélectionner un point de données aléatoire
        t = np.random.randint(0, n_data)
        
        prod = float(prod_vals[t])
        rend = float(rend_vals[t])
        vap = float(vap_vals[t])
        anom = np.random.uniform(-0.3, 0.1)
        
        state = discretize_state(prod, rend, vap, anom)
        
        # Epsilon-greedy
        if np.random.random() < epsilon:
            action = np.random.randint(N_ACTIONS)
        else:
            action = np.argmax(q_table[state])
        
        # Simuler récompense
        reward = _simulate_reward(action, prod, rend, anom)
        
        # Simuler état suivant
        next_prod = prod + np.random.normal(0, 20)
        next_rend = rend + np.random.normal(0, 1)
        next_state = discretize_state(next_prod, next_rend, vap, anom * 0.9)
        
        # Mise à jour Q
        q_table[state, action] += alpha * (
            reward + gamma * np.max(q_table[next_state]) - q_table[state, action]
        )
        
        epsilon *= eps_decay
        rewards_history.append(float(reward))
    
    save_q_table(q_table)
    
    # Statistiques convergence
    window = min(100, len(rewards_history))
    avg_rewards = [
        float(np.mean(rewards_history[max(0, i-window):i+1]))
        for i in range(0, len(rewards_history), 50)
    ]
    
    return {
        "episodes": episodes,
        "final_epsilon": round(float(epsilon), 4),
        "avg_reward_final": round(float(np.mean(rewards_history[-100:])), 3),
        "rewards_history": avg_rewards,
        "n_states": N_STATES,
        "n_actions": N_ACTIONS,
        "actions": ACTIONS
    }


def _simulate_reward(action: int, prod: float, rend: float, anom: float) -> float:
    """Calcule la récompense simulée pour une action."""
    base_reward = (prod - 700) / 100  # Bonus si prod > 700 MWh
    
    action_rewards = {
        0: 0.5 if prod < 800 else -0.2,   # Augmenter GTA1
        1: 0.5 if prod < 800 else -0.2,   # Augmenter GTA3
        2: 0.3,                             # Optimiser soutirage
        3: 0.1,                             # Chaudière auxiliaire
        4: 0.4 if anom < -0.1 else -0.1,  # Maintenance si anomalie
        5: -0.3 if prod < 700 else 0.2,   # Réduire GTA1
        6: 0.0                             # Ne rien faire
    }
    
    rend_bonus = (rend - 42) / 10
    anom_penalty = -1.0 if anom < -0.15 else 0
    
    return float(base_reward + action_rewards.get(action, 0) + rend_bonus * 0.3 + anom_penalty)


def get_recommendation(
    prod_total: float,
    rendement: float,
    vapeur_hp: float,
    anomalie_score: float
) -> Dict[str, Any]:
    """Retourne la recommandation RL pour un état donné."""
    q_table = load_q_table()
    state = discretize_state(prod_total, rendement, vapeur_hp, anomalie_score)
    
    q_values = q_table[state]
    best_action_idx = int(np.argmax(q_values))
    confidence = float(np.max(q_values))
    
    # Normalize pour affichage
    q_min, q_max = q_values.min(), q_values.max()
    if q_max > q_min:
        q_normalized = ((q_values - q_min) / (q_max - q_min) * 100).tolist()
    else:
        q_normalized = [100 / N_ACTIONS] * N_ACTIONS
    
    return {
        "state": state,
        "recommended_action": ACTIONS[best_action_idx],
        "action_index": best_action_idx,
        "confidence": round(confidence, 3),
        "q_values": {ACTIONS[i]: round(float(q_normalized[i]), 1) for i in range(N_ACTIONS)},
        "estimated_gain_mwh": round(abs(confidence) * 15000, 0),
    }


def train_ppo(data: pd.DataFrame) -> Dict[str, Any]:
    try:
        env = make_vec_env(lambda: GTAEnvironment(data), n_envs=1)
        model = PPO("MlpPolicy", env, verbose=0, n_steps=512, batch_size=64, n_epochs=5)
        model.learn(total_timesteps=10000)
        model.save(str(PPO_PATH))

        return {
            "status": "success",
            "algorithm": "PPO",
            "timesteps": 10000,
            "model_path": str(PPO_PATH)
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


import gymnasium as gym
from gymnasium import spaces

class GTAEnvironment(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, data: pd.DataFrame):
        super().__init__()
        self.data = data.reset_index(drop=True)
        self.n_data = len(self.data)
        self.current_step = 0

        self.observation_space = spaces.Box(
            low=np.array([0, 0, 0, -1], dtype=np.float32),
            high=np.array([2000, 100, 500, 1], dtype=np.float32),
            dtype=np.float32,
        )
        self.action_space = spaces.Discrete(N_ACTIONS)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.current_step = np.random.randint(0, self.n_data)
        return self._get_obs(), {}

    def step(self, action):
        obs = self._get_obs()
        reward = _simulate_reward(int(action), float(obs[0]), float(obs[1]), float(obs[3]))
        self.current_step = (self.current_step + 1) % self.n_data
        terminated = False
        truncated = False
        return self._get_obs(), reward, terminated, truncated, {}

    def _get_obs(self):
        row = self.data.iloc[self.current_step]
        return np.array([
            float(row.get('prod_total_mwh', 700)),
            float(row.get('gta1_rendement_moy', 42)),
            float(row.get('vapeur_hp_adm', 200)),
            np.random.uniform(-0.2, 0.1),
        ], dtype=np.float32)