import dash
from dash import dcc, html, Input, Output
import plotly.graph_objects as go
import pandas as pd
from utils.styles import COLORS, card_style, kpi_card_style
from utils.api_client import get


def layout_dashboard():
    return html.Div([
        # KPI row
        html.Div(
            id='kpi-cards',
            style={'display': 'grid', 'gridTemplateColumns': 'repeat(4,1fr)', 'gap': '16px', 'marginBottom': '20px'},
        ),
        # Charts row 1
        html.Div(style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px'}, children=[
            html.Div(style=card_style, children=[
                html.H5("Production GTA (MWh/mois)", style={'color': COLORS['text_primary'], 'marginBottom': '10px'}),
                dcc.Graph(id='chart-production', style={'height': '280px'}),
            ]),
            html.Div(style=card_style, children=[
                html.H5("Rendement Moyen (%)", style={'color': COLORS['text_primary'], 'marginBottom': '10px'}),
                dcc.Graph(id='chart-rendement', style={'height': '280px'}),
            ]),
        ]),
        # Charts row 2
        html.Div(style={'display': 'grid', 'gridTemplateColumns': '1fr 1fr', 'gap': '16px', 'marginTop': '16px'}, children=[
            html.Div(style=card_style, children=[
                html.H5("Débit Vapeur HP Admission (t/h)", style={'color': COLORS['text_primary'], 'marginBottom': '10px'}),
                dcc.Graph(id='chart-vapeur', style={'height': '260px'}),
            ]),
            html.Div(style=card_style, children=[
                html.H5("Répartition Production par GTA", style={'color': COLORS['text_primary'], 'marginBottom': '10px'}),
                dcc.Graph(id='chart-pie-gta', style={'height': '260px'}),
            ]),
        ]),
    ])


def register_dashboard_callbacks(app):
    @app.callback(
        [Output('kpi-cards', 'children'),
         Output('chart-production', 'figure'),
         Output('chart-rendement', 'figure'),
         Output('chart-vapeur', 'figure'),
         Output('chart-pie-gta', 'figure')],
        [Input('interval-refresh', 'n_intervals'),
         Input('main-tabs', 'value')],
    )
    def update_dashboard(n, tab):
        if tab != 'tab-dashboard':
            return dash.no_update, dash.no_update, dash.no_update, dash.no_update, dash.no_update

        kpis = get('/data/kpis')
        monthly = get('/data/monthly')

        if 'error' in kpis:
            err = html.Div(kpis['error'], style={'color': COLORS['accent_red'], 'padding': '20px'})
            return [err], _empty_fig(), _empty_fig(), _empty_fig(), _empty_fig()

        df = pd.DataFrame(monthly.get('data', []))

        # --- KPI Cards ---
        kpi_items = [
            ("⚡ Production Totale", f"{kpis.get('prod_total_mwh', 0):.0f} MWh", COLORS['accent_blue']),
            ("🔧 Rendement GTA1", f"{kpis.get('gta1_rendement', 0):.2f} %", COLORS['accent_green']),
            ("🔧 Rendement GTA3", f"{kpis.get('gta3_rendement', 0):.2f} %", COLORS['accent_orange']),
            ("💨 Vapeur HP Adm.", f"{kpis.get('vapeur_hp_adm', 0):.0f} t/h", COLORS['accent_yellow']),
        ]
        cards = [
            html.Div(style={**kpi_card_style, 'borderTopColor': color}, children=[
                html.P(label, style={'color': COLORS['text_muted'], 'fontSize': '12px', 'marginBottom': '4px'}),
                html.H4(value, style={'color': COLORS['text_primary'], 'margin': 0}),
                html.P(f"Mois: {kpis.get('mois_actuel', 'N/A')}",
                       style={'color': COLORS['text_muted'], 'fontSize': '11px', 'marginTop': '4px'}),
            ])
            for label, value, color in kpi_items
        ]

        if df.empty:
            return cards, _empty_fig(), _empty_fig(), _empty_fig(), _empty_fig()

        bg = COLORS['bg_card']

        # Production bar
        fig_prod = go.Figure()
        for col, name, color in [
            ('gta1_energie_mwh', 'GTA1', COLORS['accent_blue']),
            ('gta2_energie_mwh', 'GTA2', COLORS['accent_orange']),
            ('gta3_energie_mwh', 'GTA3', COLORS['accent_green']),
        ]:
            if col in df.columns:
                fig_prod.add_trace(go.Bar(x=df['mois'], y=df[col], name=name, marker_color=color))
        fig_prod.update_layout(**_dark_layout(bg), barmode='group')

        # Rendement line
        fig_rend = go.Figure()
        for col, name, color in [
            ('gta1_rendement_moy', 'GTA1', COLORS['accent_blue']),
            ('gta3_rendement_moy', 'GTA3', COLORS['accent_green']),
        ]:
            if col in df.columns:
                fig_rend.add_trace(go.Scatter(x=df['mois'], y=df[col], name=name,
                                              mode='lines+markers', line=dict(color=color, width=2)))
        fig_rend.add_hline(y=42, line_dash='dash', line_color=COLORS['accent_red'], annotation_text='Seuil 42%')
        fig_rend.update_layout(**_dark_layout(bg))

        # Vapeur area
        fig_vap = go.Figure()
        if 'vapeur_hp_adm' in df.columns:
            fig_vap.add_trace(go.Scatter(x=df['mois'], y=df['vapeur_hp_adm'],
                                         fill='tozeroy', line=dict(color=COLORS['accent_yellow'], width=2)))
        fig_vap.update_layout(**_dark_layout(bg))

        # Pie
        last = df.iloc[-1] if len(df) > 0 else {}
        vals = [
            float(last.get('gta1_energie_mwh') or 0),
            float(last.get('gta2_energie_mwh') or 0),
            float(last.get('gta3_energie_mwh') or 0),
        ]
        fig_pie = go.Figure(go.Pie(
            labels=['GTA1', 'GTA2', 'GTA3'], values=vals, hole=0.4,
            marker=dict(colors=[COLORS['accent_blue'], COLORS['accent_orange'], COLORS['accent_green']]),
        ))
        fig_pie.update_layout(**_dark_layout(bg))

        return cards, fig_prod, fig_rend, fig_vap, fig_pie


def _empty_fig():
    fig = go.Figure()
    fig.update_layout(**_dark_layout(COLORS['bg_card']))
    return fig


def _dark_layout(bg):
    return dict(
        template='plotly_dark',
        paper_bgcolor=bg,
        plot_bgcolor=bg,
        margin=dict(l=0, r=0, t=0, b=0),
        legend=dict(orientation='h'),
    )