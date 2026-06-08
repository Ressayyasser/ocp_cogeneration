import dash
from dash import dcc, html, Input, Output
import dash_bootstrap_components as dbc

from utils.styles import COLORS
from components import (
    create_header,
    layout_dashboard, register_dashboard_callbacks,
    layout_gta, register_gta_callbacks,
    layout_pcmci, register_pcmci_callbacks,
    layout_anomalies, register_anomaly_callbacks,
    layout_rl, register_rl_callbacks,
    layout_shap, register_shap_callbacks,
    layout_ppo, register_ppo_callbacks,
    layout_control, register_control_callbacks,
)

app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.CYBORG],
    title="OCP GTA — Digital Twin",
    suppress_callback_exceptions=True,
)

TAB_STYLE = {'color': COLORS['text_muted'], 'backgroundColor': COLORS['bg_panel']}
TAB_SELECTED = {
    'color': COLORS['text_primary'],
    'backgroundColor': COLORS['bg_dark'],
}

app.layout = html.Div(
    style={'backgroundColor': COLORS['bg_dark'], 'minHeight': '100vh',
           'fontFamily': 'Segoe UI, system-ui, sans-serif'},
    children=[
        create_header(),

        dcc.Tabs(
            id='main-tabs',
            value='tab-dashboard',
            style={'backgroundColor': COLORS['bg_panel']},
            colors={'border': COLORS['border'], 'primary': COLORS['accent_blue'],
                    'background': COLORS['bg_panel']},
            children=[
                dcc.Tab(label='📊 Dashboard',         value='tab-dashboard',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': f'2px solid {COLORS["accent_blue"]}'}),
                dcc.Tab(label='🏭 GTA Visualisation', value='tab-gta',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': f'2px solid {COLORS["accent_orange"]}'}),
                dcc.Tab(label='🕸️ DAG Causal PCMCI',  value='tab-pcmci',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': f'2px solid {COLORS["accent_green"]}'}),
                dcc.Tab(label='🚨 Anomalies',          value='tab-anomalies',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': f'2px solid {COLORS["accent_red"]}'}),
                dcc.Tab(label='🤖 Agent RL',           value='tab-rl',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': f'2px solid {COLORS["accent_yellow"]}'}),
                dcc.Tab(label='💡 SHAP Insights',      value='tab-shap',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': '2px solid #a371f7'}),
                dcc.Tab(label='🎮 PPO Training',       value='tab-ppo',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': '2px solid #39d353'}),
                dcc.Tab(label='🕹️ Contrôle Temps Réel', value='tab-control',
                        style=TAB_STYLE, selected_style={**TAB_SELECTED, 'borderTop': '2px solid #f78166'}),
            ],
        ),

        # Tab content
        html.Div(id='tab-content', style={'padding': '20px'}),

        # Global stores & interval
        dcc.Interval(id='interval-refresh', interval=30_000, n_intervals=0),
    ],
)


# ── Tab routing ────────────────────────────────────────────────
LAYOUTS = {
    'tab-dashboard': layout_dashboard,
    'tab-gta':       layout_gta,
    'tab-pcmci':     layout_pcmci,
    'tab-anomalies': layout_anomalies,
    'tab-rl':        layout_rl,
    'tab-shap':      layout_shap,
    'tab-ppo':       layout_ppo,
    'tab-control':   layout_control,
}


@app.callback(Output('tab-content', 'children'), Input('main-tabs', 'value'))
def render_tab(tab):
    return LAYOUTS.get(tab, layout_dashboard)()


# ── Register all component callbacks ──────────────────────────
register_dashboard_callbacks(app)
register_gta_callbacks(app)
register_pcmci_callbacks(app)
register_anomaly_callbacks(app)
register_rl_callbacks(app)
register_shap_callbacks(app)
register_ppo_callbacks(app)
register_control_callbacks(app)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8050)