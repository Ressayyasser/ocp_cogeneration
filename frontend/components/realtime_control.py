import numpy as np
import dash
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
from utils.styles import COLORS, card_style
from utils.api_client import get, post


def layout_control():
    return html.Div([
        html.Div(style={'display': 'grid', 'gridTemplateColumns': '1fr 2fr', 'gap': '16px'}, children=[
            # Control panel
            html.Div([
                html.Div(style={**card_style, 'borderTop': f'3px solid {COLORS["accent_red"]}'}, children=[
                    html.H5("🕹️ Consignes GTA", style={'color': COLORS['text_primary'], 'marginBottom': '16px'}),
                    _ctrl_slider('ctrl-debit-gta1', 'Débit GTA1 (t/h)', 100, 250, 5, 200),
                    _ctrl_slider('ctrl-debit-gta3', 'Débit GTA3 (t/h)', 100, 250, 5, 200),
                    _ctrl_slider('ctrl-soutir-mp', 'Soutirage MP (%)', 50, 100, 5, 75),
                    html.Button("⚡ Simuler", id='btn-simulate-control', n_clicks=0, style={
                        'backgroundColor': COLORS['accent_red'], 'color': 'white',
                        'border': 'none', 'padding': '10px 0', 'borderRadius': '6px',
                        'marginTop': '16px', 'width': '100%', 'cursor': 'pointer',
                        'fontWeight': '700', 'fontSize': '14px',
                    }),
                    html.Div(id='control-output', style={'marginTop': '12px'}),
                ]),

                html.Div(style={**card_style, 'borderLeft': f'4px solid {COLORS["accent_red"]}'}, children=[
                    html.H6("⚠️ Alertes", style={'color': COLORS['text_primary']}),
                    html.Div(id='system-alerts'),
                ]),
            ]),

            # Charts
            html.Div([
                html.Div(style=card_style, children=[
                    html.H5("📊 Simulation Puissance (MW)", style={'color': COLORS['text_primary']}),
                    dcc.Graph(id='realtime-chart', style={'height': '360px'}),
                ]),
                html.Div(style=card_style, children=[
                    html.H6("KPIs Temps Réel", style={'color': COLORS['text_primary']}),
                    html.Div(id='realtime-kpis',
                            style={'display': 'grid', 'gridTemplateColumns': 'repeat(3,1fr)', 'gap': '12px'}),
                ]),
            ]),
        ]),
    ])


def _ctrl_slider(id_, label, min_, max_, step, val):
    return html.Div(style={'marginBottom': '14px'}, children=[
        html.Label(label, style={'color': COLORS['text_muted'], 'fontSize': '12px',
                                 'display': 'block', 'marginBottom': '4px'}),
        dcc.Slider(id=id_, min=min_, max=max_, step=step, value=val,
                  marks={min_: str(min_), max_: str(max_)},
                  tooltip={'placement': 'bottom', 'always_visible': False}),
    ])

def hex_to_rgba(hex_color, alpha):
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return f'rgba({r}, {g}, {b}, {alpha})'

def register_control_callbacks(app):
    @app.callback(
        [Output('realtime-chart', 'figure'),
         Output('control-output', 'children'),
         Output('system-alerts', 'children'),
         Output('realtime-kpis', 'children')],
        [Input('btn-simulate-control', 'n_clicks'),
         Input('interval-refresh', 'n_intervals')],
        [State('ctrl-debit-gta1', 'value'),
         State('ctrl-debit-gta3', 'value'),
         State('ctrl-soutir-mp', 'value')],
    )
    
    def update_control(n_clicks, n_interval, debit1, debit3, soutir):
        debit1 = debit1 or 200
        debit3 = debit3 or 200
        soutir = soutir or 75

        t = np.linspace(0, 24, 200)
        # Simulate with noise
        p1 = debit1 * 0.118 + np.random.normal(0, 0.5, 200)
        p3 = debit3 * 0.118 + np.random.normal(0, 0.5, 200)
        p_total = p1 + p3

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=t, y=p1, name=f'GTA1 ({debit1} t/h)',
                                 line=dict(color=COLORS['accent_blue'], width=2)))
        fig.add_trace(go.Scatter(x=t, y=p3, name=f'GTA3 ({debit3} t/h)',
                                 line=dict(color=COLORS['accent_green'], width=2)))
        fig.add_trace(go.Scatter(x=t, y=p_total, name='Total',
                                 line=dict(color=COLORS['accent_orange'], width=2.5, dash='dash'),
                                 fill='tozeroy', fillcolor=hex_to_rgba(COLORS['accent_orange'], 0.09)))
        fig.add_hline(y=47, line_dash='dot', line_color=COLORS['accent_red'],
                     annotation_text='Max 47 MW/turbine')
        fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                         plot_bgcolor=COLORS['bg_card'],
                         margin=dict(l=0, r=0, t=0, b=0),
                         xaxis_title='Heure', yaxis_title='Puissance (MW)',
                         legend=dict(orientation='h'))

        # Control output
        p1_est = round(float(np.mean(p1)), 2)
        p3_est = round(float(np.mean(p3)), 2)
        ctrl_out = html.Div([
            _ctrl_info("GTA1", debit1, p1_est, COLORS['accent_blue']),
            _ctrl_info("GTA3", debit3, p3_est, COLORS['accent_green']),
            html.Div(f"Soutirage MP: {soutir}%",
                    style={'color': COLORS['accent_yellow'], 'fontSize': '12px', 'marginTop': '4px'}),
        ])

        # Alerts
        alerts = []
        if debit1 > 230:
            alerts.append(_alert("⚠️ GTA1: Débit élevé — risque surcharge (>230 t/h)", COLORS['accent_yellow']))
        if debit3 > 230:
            alerts.append(_alert("⚠️ GTA3: Débit élevé — risque surcharge (>230 t/h)", COLORS['accent_yellow']))
        if p1_est > 45:
            alerts.append(_alert("🔴 GTA1: Puissance proche max (>45 MW)", COLORS['accent_red']))
        if not alerts:
            alerts = [_alert("✅ Système nominal — aucune alerte", COLORS['accent_green'])]

        # KPIs
        kpis_divs = [
            _kpi_mini("P. GTA1", f"{p1_est} MW", COLORS['accent_blue']),
            _kpi_mini("P. GTA3", f"{p3_est} MW", COLORS['accent_green']),
            _kpi_mini("P. Totale", f"{round(p1_est+p3_est, 2)} MW", COLORS['accent_orange']),
        ]

        return fig, ctrl_out, alerts, kpis_divs


def _ctrl_info(name, debit, power, color):
    return html.Div(style={'marginBottom': '4px'}, children=[
        html.Span(f"{name}: ", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
        html.Span(f"{debit} t/h → {power} MW",
                 style={'color': color, 'fontSize': '12px', 'fontWeight': '600'}),
    ])


def _alert(msg, color):
    return html.Div(msg, style={
        'color': color, 'fontSize': '12px', 'padding': '6px 8px',
        'marginBottom': '4px', 'borderLeft': f'3px solid {color}',
        'backgroundColor': color + '12', 'borderRadius': '0 4px 4px 0',
    })


def _kpi_mini(label, value, color):
    return html.Div(style={'backgroundColor': COLORS['bg_panel'], 'padding': '10px',
                           'borderRadius': '6px', 'textAlign': 'center'}, children=[
        html.P(label, style={'color': COLORS['text_muted'], 'fontSize': '11px', 'margin': '0 0 4px'}),
        html.H5(value, style={'color': color, 'margin': 0}),
    ])