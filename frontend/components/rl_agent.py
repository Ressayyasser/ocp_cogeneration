import dash
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
from utils.styles import COLORS, card_style
from utils.api_client import get, post


ACTIONS = [
    "Augmenter charge GTA1",
    "Augmenter charge GTA3",
    "Optimiser soutirage vapeur MP",
    "Activer chaudière auxiliaire",
    "Maintenance préventive condenseurs",
    "Réduire charge GTA1",
    "Ne rien faire",
]


def layout_rl():
    return html.Div([
        html.Div(style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px'}, children=[
            # Sliders
            html.Div(style=card_style, children=[
                html.H5("🎛️ Simulateur What-If — État GTA",
                        style={'color': COLORS['text_primary'], 'marginBottom': '16px'}),
                _slider_group('sl-prod', 'Production Totale (MWh)', 300, 1500, 50, 750, '300', '1500'),
                _slider_group('sl-rend', 'Rendement Moyen (%)', 30, 55, 1, 43, '30%', '55%'),
                _slider_group('sl-vap', 'Débit Vapeur HP (t/h)', 50, 450, 10, 200, '50', '450'),
                _slider_group('sl-anom', 'Score Anomalie', -0.4, 0.1, 0.01, 0.0, 'Critique', 'Normal'),
                html.Button("⚡ Obtenir Recommandation", id='btn-recommend', n_clicks=0, style={
                    'backgroundColor': COLORS['accent_blue'], 'color': 'white',
                    'border': 'none', 'padding': '11px 0', 'borderRadius': '6px',
                    'marginTop': '16px', 'width': '100%', 'cursor': 'pointer',
                    'fontSize': '14px', 'fontWeight': '700', 'letterSpacing': '0.5px',
                }),
            ]),

            # Recommendation + Q-values
            html.Div([
                html.Div(id='rl-recommendation-card',
                        style={**card_style, 'borderTop': f'3px solid {COLORS["accent_yellow"]}'}),
                html.Div(style=card_style, children=[
                    html.H6("Valeurs Q par Action", style={'color': COLORS['text_primary']}),
                    dcc.Graph(id='q-values-chart', style={'height': '240px'}),
                ]),
            ]),
        ]),

        # Training
        html.Div(style=card_style, children=[
            html.H5("🏋️ Entraînement Q-Learning",
                    style={'color': COLORS['text_primary'], 'marginBottom': '12px'}),
            html.Div(style={'display': 'flex', 'gap': '16px', 'alignItems': 'flex-end',
                           'flexWrap': 'wrap'}, children=[
                html.Div([
                    html.Label("Épisodes", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
                    dcc.Input(id='input-episodes', type='number', value=2000,
                             min=100, max=10000, step=100,
                             style={'backgroundColor': COLORS['bg_panel'], 'color': COLORS['text_primary'],
                                    'border': f'1px solid {COLORS["border"]}', 'padding': '6px 10px',
                                    'borderRadius': '4px', 'width': '110px'}),
                ]),
                html.Button("🚀 Lancer Entraînement", id='btn-train', n_clicks=0, style={
                    'backgroundColor': COLORS['accent_green'], 'color': '#0d1117',
                    'border': 'none', 'padding': '8px 20px', 'borderRadius': '6px',
                    'cursor': 'pointer', 'fontWeight': '700',
                }),
            ]),
            dcc.Loading(html.Div(id='train-result', style={'marginTop': '16px'})),
        ]),
    ])


def _slider_group(id_, label, min_, max_, step, val, low_label, high_label):
    return html.Div(style={'marginBottom': '14px'}, children=[
        html.Label(label, style={'color': COLORS['text_muted'], 'fontSize': '12px', 'marginBottom': '4px',
                                 'display': 'block'}),
        dcc.Slider(id=id_, min=min_, max=max_, step=step, value=val,
                  marks={min_: low_label, max_: high_label},
                  tooltip={'placement': 'bottom', 'always_visible': False}),
    ])


def register_rl_callbacks(app):
    @app.callback(
        [Output('rl-recommendation-card', 'children'),
         Output('q-values-chart', 'figure')],
        Input('btn-recommend', 'n_clicks'),
        [State('sl-prod', 'value'), State('sl-rend', 'value'),
         State('sl-vap', 'value'), State('sl-anom', 'value')],
        prevent_initial_call=True,
    )
    def get_recommendation(n, prod, rend, vap, anom):
        result = post('/recommend', {
            'prod_total': prod, 'rendement': rend,
            'vapeur_hp': vap, 'anomalie_score': anom,
        })

        if 'error' in result:
            return html.Div(result['error'], style={'color': COLORS['accent_red']}), _ef()

        action = result.get('recommended_action', 'N/A')
        confidence = result.get('confidence', 0)
        gain = result.get('estimated_gain_mwh', 0)
        q_vals = result.get('q_values', {})
        state_id = result.get('state', 'N/A')

        card = html.Div([
            html.P("🎯 Recommandation Optimale",
                  style={'color': COLORS['text_muted'], 'fontSize': '11px', 'marginBottom': '4px'}),
            html.H4(action, style={'color': COLORS['accent_yellow'], 'marginBottom': '12px'}),
            _val_row("Confiance", f"{confidence:.3f}", COLORS['accent_green']),
            _val_row("Gain estimé", f"+{gain:,.0f} MWh", COLORS['accent_blue']),
            _val_row("État RL", f"s={state_id}", COLORS['text_primary']),
        ])

        # Q-values bar chart
        actions = list(q_vals.keys())
        values = list(q_vals.values())
        colors = [COLORS['accent_yellow'] if a == action else COLORS['accent_blue'] for a in actions]

        fig = go.Figure(go.Bar(
            x=values, y=actions, orientation='h',
            marker=dict(color=colors, line=dict(color='rgba(0,0,0,0)', width=0)),
            text=[f"{v:.1f}" for v in values], textposition='outside',
            textfont=dict(color=COLORS['text_muted'], size=9),
        ))
        fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                         plot_bgcolor=COLORS['bg_card'],
                         margin=dict(l=0, r=0, t=0, b=0),
                         xaxis_title='Valeur Q (%)',
                         yaxis=dict(tickfont=dict(size=9)))
        return card, fig

    @app.callback(
        Output('train-result', 'children'),
        Input('btn-train', 'n_clicks'),
        State('input-episodes', 'value'),
        prevent_initial_call=True,
    )
    def train_rl(n, episodes):
        result = post('/train', {'episodes': episodes or 2000, 'algorithm': 'q_learning'})

        if 'error' in result:
            return html.Div(result['error'], style={'color': COLORS['accent_red']})

        avg_r = result.get('avg_reward_final', 0)
        eps = result.get('final_epsilon', 0)
        rh = result.get('rewards_history', [])

        fig = go.Figure(go.Scatter(y=rh, mode='lines',
                                   line=dict(color=COLORS['accent_green'], width=2),
                                   fill='tozeroy', fillcolor='rgba(63, 185, 80, 0.09)'))
        fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                         plot_bgcolor=COLORS['bg_card'],
                         height=180, margin=dict(l=0, r=0, t=0, b=0),
                         yaxis_title='Récompense moy.')

        return html.Div([
            html.Div(style={'display': 'grid', 'gridTemplateColumns': 'repeat(3,1fr)',
                           'gap': '12px', 'marginBottom': '12px'}, children=[
                _kpi_mini("Récompense Finale", f"{avg_r:.3f}", COLORS['accent_green']),
                _kpi_mini("Epsilon Final", f"{eps:.4f}", COLORS['accent_yellow']),
                _kpi_mini("Épisodes", str(result.get('episodes', 0)), COLORS['accent_blue']),
            ]),
            dcc.Graph(figure=fig),
        ])


def _val_row(label, value, color):
    return html.Div(style={'display': 'flex', 'justifyContent': 'space-between',
                           'borderBottom': f'1px solid {COLORS["border"]}',
                           'padding': '5px 0', 'fontSize': '13px'}, children=[
        html.Span(label, style={'color': COLORS['text_muted']}),
        html.Span(value, style={'color': color, 'fontWeight': '600'}),
    ])


def _kpi_mini(label, value, color):
    return html.Div(style={'backgroundColor': COLORS['bg_panel'], 'padding': '10px',
                           'borderRadius': '6px', 'textAlign': 'center'}, children=[
        html.P(label, style={'color': COLORS['text_muted'], 'fontSize': '11px', 'marginBottom': '2px'}),
        html.H5(value, style={'color': color, 'margin': 0}),
    ])


def _ef():
    fig = go.Figure()
    fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                     plot_bgcolor=COLORS['bg_card'], margin=dict(l=0, r=0, t=0, b=0))
    return fig