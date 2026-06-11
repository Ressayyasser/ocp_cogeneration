import dash
from dash import dcc, html, Input, Output, State
import dash_bootstrap_components as dbc
import plotly.graph_objs as go
from dash.exceptions import PreventUpdate
import pandas as pd
import numpy as np
import json
import uuid
from datetime import datetime
import threading
import time

from database import get_db_connection, init_db

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY],
                title="OCP - GTA SCADA Simulator", suppress_callback_exceptions=True)

# ====================== GLOBAL STATE ======================
current_sim_id = str(uuid.uuid4())[:12]
simulation_running = True
current_scenario = "normal"

base_params = {
    "debit_adm": 195.0, "t_adm": 460.0, "p_adm": 54.8,
    "debit_sout": 148.0, "t_sout": 250.0, "p_sout": 8.0,
    "energie_mwh": 580.0, "rendement": 41.5
}

drift_factor = 0.0

def generate_data_point(scenario: str, params: dict):
    global drift_factor
    data = params.copy()
    
    noise = np.random.normal(0, 0.35)
    
    if scenario != "normal":
        drift_factor = min(1.0, drift_factor + 0.012)
        intensity = drift_factor
        
        if scenario == "mild_anomaly":
            data["rendement"] -= 1.6 * intensity
            data["debit_adm"] *= (1 - 0.035 * intensity)
        elif scenario == "severe_anomaly":
            data["rendement"] -= 4.2 * intensity
            data["debit_adm"] *= (1 - 0.085 * intensity)
        elif scenario == "fouling":
            data["t_adm"] += 7 * intensity
            data["rendement"] -= 2.6 * intensity
    
    data["t_adm"] += noise
    data["p_adm"] += noise * 0.05
    data["energie_mwh"] = round(data["debit_adm"] * 2.95, 2)
    data["rendement"] = round(max(34.0, min(44.0, data["rendement"])), 2)
    data["anomaly_flag"] = 1 if scenario != "normal" else 0
    data["timestamp"] = datetime.now().isoformat()
    
    return data

def simulation_loop(simulation_id):
    global simulation_running, drift_factor, current_scenario, base_params
    drift_factor = 0.0
    init_db()
    
    conn = get_db_connection()
    conn.execute("INSERT INTO simulations VALUES (?, ?, ?, ?, ?)",
                 (simulation_id, current_scenario, json.dumps(base_params), 
                  datetime.now().isoformat(), "running"))
    conn.commit()
    
    while simulation_running:
        point = generate_data_point(current_scenario, base_params)
        
        conn.execute('''
            INSERT INTO simulation_data 
            (simulation_id, timestamp, gta_type, debit_adm, t_adm, p_adm,
             debit_sout, t_sout, p_sout, energie_mwh, rendement, anomaly_flag)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (simulation_id, point["timestamp"], "GTA1", 
              point["debit_adm"], point["t_adm"], point["p_adm"],
              point["debit_sout"], point["t_sout"], point["p_sout"],
              point["energie_mwh"], point["rendement"], point["anomaly_flag"]))
        conn.commit()
        
        time.sleep(1)
    
    conn.close()

# ====================== LAYOUT ======================
app.layout = dbc.Container([
    html.H1("🛠️ OCP Jorf Lasfar - GTA SCADA Live Simulator", className="text-center my-4"),
    
    dbc.Tabs([
        dbc.Tab(label="🎛️ Live SCADA Panel", children=[
            dbc.Row([
                dbc.Col(width=3, children=[
                    dbc.Card([
                        dbc.CardHeader("Control Panel"),
                        dbc.CardBody([
                            dbc.Label("Scenario"),
                            dcc.Dropdown(id="scenario-dropdown", 
                                options=[
                                    {"label": "🟢 Normal", "value": "normal"},
                                    {"label": "🟡 Mild Anomaly", "value": "mild_anomaly"},
                                    {"label": "🔴 Severe Anomaly", "value": "severe_anomaly"},
                                    {"label": "🔧 Fouling", "value": "fouling"},
                                ],
                                value="normal", className="mb-3"),
                            
                            html.Hr(),
                            html.H5("Manual Tuning"),
                            dbc.Label("Debit Admission (t/h)"),
                            dcc.Slider(id="slider-debit", min=160, max=240, value=195, step=1),
                            
                            dbc.Label("T° Admission (°C)"),
                            dcc.Slider(id="slider-t", min=440, max=480, value=460, step=1),
                            
                            dbc.Label("P Admission (bar)"),
                            dcc.Slider(id="slider-p", min=50, max=58, value=54.8, step=0.1),
                            
                            html.Button("Apply Changes", id="apply-btn", className="btn btn-warning w-100 mt-3"),
                        ])
                    ], className="mb-3"),
                    
                    dbc.Card([dbc.CardBody(id="status-panel")])
                ]),
                
                dbc.Col(width=9, children=[
                    dcc.Graph(id="rendement-graph", style={"height": "45vh"}),
                    dcc.Graph(id="debit-graph", style={"height": "45vh"}),
                ])
            ])
        ]),
        
        dbc.Tab(label="📊 History", children=[html.Div(id="history-div")])
    ]),
    
    dcc.Interval(id='interval', interval=1000, n_intervals=0),
    dcc.Store(id='store', data={"sim_id": current_sim_id})
], fluid=True)

# ====================== CALLBACKS ======================

@app.callback(
    Output('store', 'data'),
    Input('scenario-dropdown', 'value'),
    prevent_initial_call=True
)
def update_scenario(value):
    global current_scenario, drift_factor
    current_scenario = value
    drift_factor = 0.0
    return {"sim_id": current_sim_id}

@app.callback(
    Output('store', 'data', allow_duplicate=True),
    Input('apply-btn', 'n_clicks'),
    [State('slider-debit', 'value'), State('slider-t', 'value'), State('slider-p', 'value')],
    prevent_initial_call=True
)
def apply_parameters(n, debit, t, p):
    global base_params
    if n:
        base_params["debit_adm"] = float(debit)
        base_params["t_adm"] = float(t)
        base_params["p_adm"] = float(p)
    return {"sim_id": current_sim_id}

@app.callback(
    Output('status-panel', 'children'),
    Input('interval', 'n_intervals')
)
def update_status(n):
    conn = get_db_connection()
    df = pd.read_sql(f"SELECT rendement, anomaly_flag FROM simulation_data WHERE simulation_id = '{current_sim_id}' ORDER BY timestamp DESC LIMIT 1", conn)
    conn.close()
    
    if df.empty:
        return html.P("Simulation Starting...", className="text-info")
    
    rend = df.iloc[0]['rendement']
    color = "success" if rend >= 40 else "warning" if rend >= 37 else "danger"
    return html.Div([
        html.H4(f"Scenario: {current_scenario.replace('_', ' ').title()}", className="text-white"),
        html.H5(f"Rendement: {rend:.2f}%", className=f"text-{color} fw-bold")
    ])

@app.callback(
    [Output('rendement-graph', 'figure'), Output('debit-graph', 'figure')],
    Input('interval', 'n_intervals')
)
def update_graphs(n):
    conn = get_db_connection()
    df = pd.read_sql(f"""
        SELECT timestamp, rendement, debit_adm 
        FROM simulation_data 
        WHERE simulation_id = '{current_sim_id}' 
        ORDER BY timestamp DESC LIMIT 150
    """, conn)
    conn.close()
    
    if df.empty:
        raise PreventUpdate
    
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    
    fig_r = go.Figure(go.Scatter(x=df['timestamp'], y=df['rendement'], mode='lines+markers', line=dict(color='orange')))
    fig_r.update_layout(title="Rendement (%) - Live", template="plotly_dark", height=380)
    
    fig_d = go.Figure(go.Scatter(x=df['timestamp'], y=df['debit_adm'], mode='lines+markers', line=dict(color='#00ffcc')))
    fig_d.update_layout(title="Débit Admission (t/h) - Live", template="plotly_dark", height=380)
    
    return fig_r, fig_d

# Fixed History Callback
@app.callback(Output('history-div', 'children'), Input('interval', 'n_intervals'))
def show_history(n):
    conn = get_db_connection()
    df = pd.read_sql("SELECT simulation_id, scenario_type, start_time FROM simulations ORDER BY start_time DESC LIMIT 8", conn)
    conn.close()
    
    if df.empty:
        return html.P("No simulations yet.", className="text-muted")
    
    # Fixed: Removed 'dark=True'
    table = dbc.Table.from_dataframe(
        df, 
        striped=True, 
        bordered=True, 
        hover=True,
        className="table-dark"   # This works with DARKLY theme
    )
    return table

# ====================== START ======================
if __name__ == '__main__':
    init_db()
    threading.Thread(target=simulation_loop, args=(current_sim_id,), daemon=True).start()
    app.run(debug=True, port=8051)