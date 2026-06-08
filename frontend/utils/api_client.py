import requests
import os
from typing import Optional, Dict, Any

# Dans Docker: utilise le nom du service. En local: localhost
API_BASE = os.environ.get("API_BASE", "http://backend:8000")
TIMEOUT = 15


def get(endpoint: str, params: Optional[Dict] = None) -> Dict[str, Any]:
    try:
        r = requests.get(f"{API_BASE}{endpoint}", params=params, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        return {"error": f"Backend non disponible ({API_BASE}) — vérifiez que le service backend est démarré"}
    except Exception as e:
        return {"error": str(e)}


def post(endpoint: str, payload: Dict) -> Dict[str, Any]:
    try:
        r = requests.post(f"{API_BASE}{endpoint}", json=payload, timeout=60)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        return {"error": f"Backend non disponible ({API_BASE}) — vérifiez que le service backend est démarré"}
    except Exception as e:
        return {"error": str(e)}