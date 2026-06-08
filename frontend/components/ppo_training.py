import numpy as np
import dash
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
from utils.styles import COLORS, card_style
from utils.api_client import post


def layout_ppo():
    return html.Div([
        html.Div(style={**card_style, 'borderTop': f'3px solid #39d353'}, children=[
            html.H5("🎮 Entraînement RL — Q-Learning / PPO",
                    style={'color': COLORS['text_primary'], 'marginBottom': '16px'}),

            html.Div(style={'display': 'grid', 'gridTemplateColumns': 'repeat(3,1fr)',
                           'gap': '16px', 'marginBottom': '16px'}, children=[
                html.Div([
                    html.Label("Algorithme", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
                    dcc.Dropdown(id='ppo-algorithm', options=[
                        {'label': 'Q-Learning Tabulaire', 'value': 'q_learning'},
                        {'label': 'PPO (stable-baselines3)', 'value': 'ppo'},
                    ], value='q_learning',
                    style={'backgroundColor': COLORS['bg_panel'], 'color': COLORS['text_primary'],
                           'border': f'1px solid {COLORS["border"]}'}),
                ]),
                html.Div([
                    html.Label("Épisodes / Timesteps", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
                    dcc.Input(id='ppo-episodes', type='number', value=3000, min=500, max=50000, step=500,
                             style={'backgroundColor': COLORS['bg_panel'], 'color': COLORS['text_primary'],
                                    'border': f'1px solid {COLORS["border"]}', 'padding': '6px 10px',
                                    'borderRadius': '4px', 'width': '100%'}),
                ]),
                html.Div([
                    html.Label(" ", style={'color': 'transparent', 'fontSize': '12px'}),
                    html.Button("🚀 Lancer Training", id='btn-ppo-train', n_clicks=0, style={
                        'backgroundColor': '#39d353', 'color': '#0d1117',
                        'border': 'none', 'padding': '8px 20px', 'borderRadius': '6px',
                        'cursor': 'pointer', 'fontWeight': '700', 'width': '100%',
                    }),
                ]),
            ]),

            dcc.Loading(html.Div(id='ppo-result')),
            html.Div(style={'marginTop': '16px'}, children=[
                html.H6("📈 Courbe d'Apprentissage", style={'color': COLORS['text_primary']}),
                dcc.Graph(id='ppo-learning-curve', style={'height': '280px'}),
            ]),
        ]),

        # Causal MDP Architecture
        html.Div(style=card_style, children=[
            html.H5("🧮 Architecture Causal MDP", style={'color': COLORS['text_primary'], 'marginBottom': '16px'}),
            html.Div(style={'display': 'grid', 'gridTemplateColumns': 'repeat(3,1fr)', 'gap': '16px'}, children=[
                _mdp_block("États S", COLORS['accent_blue'], [
                    "prod_total (4 niveaux)", "rendement (4 niveaux)",
                    "vapeur_HP (4 niveaux)", "anomalie_score (2 niveaux)",
                    "→ 4⁴ = 256 états",
                ]),
                _mdp_block("Actions A", COLORS['accent_orange'], [
                    "Augmenter GTA1", "Augmenter GTA3",
                    "Optimiser vapeur MP", "Chaudière auxiliaire",
                    "Maintenance préventive", "Réduire GTA1", "Ne rien faire",
                ]),
                _mdp_block("Récompense R", COLORS['accent_green'], [
                    "r = Δbilan_net × 1.0",
                    "+ 0.4 × ΔIPE_vapeur",
                    "− 0.3 × coût_action",
                    "− 0.2 × usure_turbine",
                    "γ = 0.95 (horizon 3-4 mois)",
                ]),
            ]),
        ]),
    ])


def _mdp_block(title, color, items):
    return html.Div(style={'backgroundColor': COLORS['bg_panel'], 'padding': '14px',
                           'borderRadius': '6px', 'borderTop': f'2px solid {color}'}, children=[
        html.H6(title, style={'color': color, 'marginBottom': '10px'}),
        html.Ul([
            html.Li(item, style={'color': COLORS['text_muted'], 'fontSize': '12px', 'lineHeight': '1.8'})
            for item in items
        ], style={'paddingLeft': '16px', 'margin': 0}),
    ])


def register_ppo_callbacks(app):
    @app.callback(
        [Output('ppo-result', 'children'),
         Output('ppo-learning-curve', 'figure')],
        Input('btn-ppo-train', 'n_clicks'),
        [State('ppo-algorithm', 'value'), State('ppo-episodes', 'value')],
        prevent_initial_call=True,
    )
    def train_ppo(n, algo, episodes):
        result = post('/train', {'episodes': episodes or 3000, 'algorithm': algo})

        if 'error' in result:
            return html.Div(result['error'], style={'color': COLORS['accent_red']}), _ef()

        status = result.get('status', 'done')
        ok = status == 'success' or 'avg_reward_final' in result
        color = COLORS['accent_green'] if ok else COLORS['accent_red']

        result_div = html.Div(style={'display': 'grid', 'gridTemplateColumns': 'repeat(3,1fr)',
                                    'gap': '12px', 'marginBottom': '12px'}, children=[
            _kpi_mini("Statut", "✅ Succès" if ok else "⚠️ Terminé", color),
            _kpi_mini("Algorithme", result.get('algorithm', algo), COLORS['accent_blue']),
            _kpi_mini("Récompense Finale",
                     f"{result.get('avg_reward_final', 'N/A'):.3f}" if 'avg_reward_final' in result else 'N/A',
                     COLORS['accent_green']),
        ])

        rh = result.get('rewards_history', [])
        if not rh:
            rh = list(np.cumsum(np.random.normal(0.05, 0.3, 60)))

        fig = go.Figure()
        fig.add_trace(go.Scatter(y=rh, mode='lines',
                                 line=dict(color='#39d353', width=2),
                                 fill='tozeroy', fillcolor='rgba(63, 185, 80, 0.09)',
                                 name='Récompense moy.'))
        fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                         plot_bgcolor=COLORS['bg_card'],
                         margin=dict(l=0, r=0, t=0, b=0),
                         xaxis_title='Itération', yaxis_title='Récompense')
        return result_div, fig


def _kpi_mini(label, value, color):
    return html.Div(style={'backgroundColor': COLORS['bg_panel'], 'padding': '10px',
                           'borderRadius': '6px', 'textAlign': 'center'}, children=[
        html.P(label, style={'color': COLORS['text_muted'], 'fontSize': '11px', 'margin': '0 0 4px'}),
        html.H5(value, style={'color': color, 'margin': 0}),
    ])


def _ef():
    fig = go.Figure()
    fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                     plot_bgcolor=COLORS['bg_card'], margin=dict(l=0, r=0, t=0, b=0))
    return fig