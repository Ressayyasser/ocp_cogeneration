import dash
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
import pandas as pd
from utils.styles import COLORS, card_style
from utils.api_client import get, post


def layout_anomalies():
    return html.Div([
        html.Div(style={'display': 'grid', 'gridTemplateColumns': '2fr 1fr', 'gap': '16px'}, children=[
            html.Div(style=card_style, children=[
                html.H5("🚨 Isolation Forest — Scores d'Anomalies",
                        style={'color': COLORS['text_primary'], 'marginBottom': '10px'}),
                dcc.Graph(id='anomaly-scatter', style={'height': '320px'}),
            ]),
            html.Div([
                html.Div(style={**card_style, 'borderTop': f'3px solid {COLORS["accent_red"]}'}, children=[
                    html.H6("Alertes Actives", style={'color': COLORS['text_primary']}),
                    html.Div(id='anomaly-badges'),
                ]),
                html.Div(style=card_style, children=[
                    html.H6("Statistiques", style={'color': COLORS['text_primary']}),
                    html.Div(id='anomaly-stats'),
                ]),
            ]),
        ]),

        # CUSUM
        html.Div(style=card_style, children=[
            html.H5("📈 Test CUSUM Causal — Rupture de Tendance",
                    style={'color': COLORS['text_primary'], 'marginBottom': '12px'}),
            html.Div(style={'display': 'flex', 'gap': '12px', 'alignItems': 'flex-end',
                           'marginBottom': '12px', 'flexWrap': 'wrap'}, children=[
                html.Div([
                    html.Label("Variable", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
                    dcc.Dropdown(
                        id='cusum-variable',
                        options=[
                            {'label': 'Production GTA1 (MWh)', 'value': 'gta1_energie_mwh'},
                            {'label': 'Production GTA3 (MWh)', 'value': 'gta3_energie_mwh'},
                            {'label': 'Rendement GTA1 (%)', 'value': 'gta1_rendement_moy'},
                            {'label': 'Production Totale', 'value': 'prod_total_mwh'},
                            {'label': 'Débit Vapeur HP', 'value': 'gta1_adm_debit'},
                        ],
                        value='gta1_energie_mwh',
                        style={'width': '260px', 'backgroundColor': COLORS['bg_panel'],
                               'color': COLORS['text_primary']},
                    ),
                ]),
                html.Div([
                    html.Label("Seuil H", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
                    dcc.Input(id='cusum-threshold', type='number', value=5.0, min=1, max=20, step=0.5,
                             style={'backgroundColor': COLORS['bg_panel'], 'color': COLORS['text_primary'],
                                    'border': f'1px solid {COLORS["border"]}', 'padding': '6px 10px',
                                    'borderRadius': '4px', 'width': '80px'}),
                ]),
                html.Button("📊 Analyser CUSUM", id='btn-cusum', n_clicks=0, style={
                    'backgroundColor': COLORS['accent_orange'], 'color': 'white',
                    'border': 'none', 'padding': '8px 16px', 'borderRadius': '6px',
                    'cursor': 'pointer', 'fontWeight': '600',
                }),
            ]),
            dcc.Loading(dcc.Graph(id='cusum-chart', style={'height': '280px'})),
        ]),

        dcc.Store(id='anomaly-store'),
    ])


def register_anomaly_callbacks(app):
    @app.callback(
        [Output('anomaly-scatter', 'figure'),
         Output('anomaly-badges', 'children'),
         Output('anomaly-stats', 'children'),
         Output('anomaly-store', 'data')],
        [Input('main-tabs', 'value'), Input('interval-refresh', 'n_intervals')],
    )
    def update_anomalies(tab, n):
        if tab != 'tab-anomalies':
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update

        result = get('/anomalies')
        monthly = get('/data/monthly')

        if 'error' in result:
            err = html.Div(result['error'], style={'color': COLORS['accent_red']})
            return _ef(), err, html.Div(), {}

        df = pd.DataFrame(monthly.get('data', []))
        scores = result.get('scores', [])
        anomalies = result.get('anomalies', [])
        anom_idx = {a['index'] for a in anomalies}

        # Scatter
        fig = go.Figure()
        if scores and not df.empty and 'mois' in df.columns:
            x_all = df['mois'][:len(scores)]
            colors_pts = [COLORS['accent_red'] if i in anom_idx else COLORS['accent_blue']
                         for i in range(len(scores))]
            sizes = [14 if i in anom_idx else 7 for i in range(len(scores))]
            symbols = ['x' if i in anom_idx else 'circle' for i in range(len(scores))]

            fig.add_trace(go.Scatter(
                x=x_all, y=scores, mode='markers+lines',
                marker=dict(color=colors_pts, size=sizes, symbol=symbols,
                           line=dict(color='white', width=0.5)),
                line=dict(color=COLORS['border'], width=1),
                name='Score IF',
            ))
            fig.add_hline(y=-0.1, line_dash='dash', line_color=COLORS['accent_red'],
                         annotation_text='Seuil anomalie (-0.1)')

        fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                         plot_bgcolor=COLORS['bg_card'], margin=dict(l=0, r=0, t=0, b=0),
                         yaxis_title='Score IF')

        # Badges
        if anomalies:
            badges = [_anomaly_badge(a) for a in anomalies[:6]]
        else:
            badges = [html.Div("✅ Aucune anomalie détectée",
                              style={'color': COLORS['accent_green'], 'padding': '8px'})]

        # Stats
        stats = html.Div([
            _stat_row("Total anomalies", str(result.get('n_anomalies', 0)), COLORS['accent_red']),
            _stat_row("Contamination", "10%", COLORS['text_primary']),
            _stat_row("Méthode", "Isolation Forest", COLORS['text_primary']),
            _stat_row("N observations", str(len(scores)), COLORS['text_primary']),
        ])

        return fig, badges, stats, result

    @app.callback(
        Output('cusum-chart', 'figure'),
        Input('btn-cusum', 'n_clicks'),
        [State('cusum-variable', 'value'), State('cusum-threshold', 'value')],
        prevent_initial_call=True,
    )
    def run_cusum(n, variable, threshold):
        result = post('/anomalies/cusum', {'variable': variable, 'threshold': threshold or 5.0})
        if 'error' in result:
            return _ef()

        cp = result.get('cusum_pos', [])
        cn = result.get('cusum_neg', [])
        alerts = result.get('alerts', [])
        h = result.get('threshold', 5)
        x = list(range(len(cp)))

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=x, y=cp, name='CUSUM+',
                                 line=dict(color=COLORS['accent_green'], width=2)))
        fig.add_trace(go.Scatter(x=x, y=cn, name='CUSUM−',
                                 line=dict(color=COLORS['accent_orange'], width=2)))
        fig.add_hline(y=h, line_dash='dash', line_color=COLORS['accent_red'],
                     annotation_text=f'H={h}')

        if alerts:
            ax = [a['index'] for a in alerts]
            ay = [cp[a['index']] for a in alerts if a['index'] < len(cp)]
            fig.add_trace(go.Scatter(x=ax, y=ay, mode='markers',
                                     marker=dict(color=COLORS['accent_red'], size=12, symbol='x-thin',
                                                line=dict(width=2, color=COLORS['accent_red'])),
                                     name='Rupture'))

        fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                         plot_bgcolor=COLORS['bg_card'],
                         margin=dict(l=0, r=0, t=10, b=0),
                         title=dict(text=f'CUSUM — {variable}',
                                   font=dict(color=COLORS['text_primary'], size=12)))
        return fig


def _anomaly_badge(a):
    color = COLORS['accent_red'] if a.get('severity') == 'HIGH' else COLORS['accent_yellow']
    return html.Div(style={
        'backgroundColor': color + '18',
        'border': f'1px solid {color}',
        'borderRadius': '6px', 'padding': '7px 10px', 'marginBottom': '6px',
    }, children=[
        html.Span(f"{'🔴' if a.get('severity') == 'HIGH' else '🟡'} {a.get('mois', '')}",
                 style={'color': color, 'fontWeight': '600', 'fontSize': '13px'}),
        html.Span(f" | Score: {a.get('score', 0):.3f} | {a.get('severity', '')}",
                 style={'color': COLORS['text_muted'], 'fontSize': '11px'}),
    ])


def _stat_row(label, value, color):
    return html.Div(style={'display': 'flex', 'justifyContent': 'space-between',
                           'borderBottom': f'1px solid {COLORS["border"]}',
                           'padding': '6px 0', 'fontSize': '13px'}, children=[
        html.Span(label, style={'color': COLORS['text_muted']}),
        html.Span(value, style={'color': color, 'fontWeight': '600'}),
    ])


def _ef():
    fig = go.Figure()
    fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                     plot_bgcolor=COLORS['bg_card'], margin=dict(l=0, r=0, t=0, b=0))
    return fig