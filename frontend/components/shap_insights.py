import shap
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
from utils.styles import COLORS, card_style
from utils.api_client import get


def layout_shap():
    return html.Div([
        html.Div(style={'display': 'grid', 'gridTemplateColumns': '2fr 1fr', 'gap': '16px'}, children=[
            html.Div(style=card_style, children=[
                html.H5("💡 Explication SHAP — Contribution par Variable",
                        style={'color': COLORS['text_primary'], 'marginBottom': '4px'}),
                html.P("Contribution de chaque variable d'état à la décision de l'agent RL",
                       style={'color': COLORS['text_muted'], 'fontSize': '12px', 'marginBottom': '12px'}),
                html.Div(style={'display': 'flex', 'gap': '12px', 'flexWrap': 'wrap',
                               'marginBottom': '12px', 'alignItems': 'flex-end'}, children=[
                    html.Div([
                        html.Label("Action ID (0–6)", style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
                        dcc.Input(id='shap-action-id', type='number', value=0, min=0, max=6,
                                 style={'backgroundColor': COLORS['bg_panel'], 'color': COLORS['text_primary'],
                                        'border': f'1px solid {COLORS["border"]}', 'padding': '6px 10px',
                                        'borderRadius': '4px', 'width': '80px'}),
                    ]),
                    html.Button("🔍 Expliquer", id='btn-shap', n_clicks=0, style={
                        'backgroundColor': '#a371f7', 'color': 'white',
                        'border': 'none', 'padding': '8px 16px', 'borderRadius': '6px',
                        'cursor': 'pointer', 'fontWeight': '600',
                    }),
                ]),
                dcc.Loading(dcc.Graph(id='shap-waterfall', style={'height': '320px'})),
            ]),

            html.Div([
                html.Div(style=card_style, children=[
                    html.H6("📋 Recommandations en Langage Naturel",
                            style={'color': COLORS['text_primary']}),
                    html.Div(id='shap-nl-explanations'),
                ]),
                html.Div(style=card_style, children=[
                    html.H6("🏆 Top 3 Facteurs Causaux",
                            style={'color': COLORS['text_primary']}),
                    dcc.Graph(id='shap-top3', style={'height': '180px'}),
                ]),
            ]),
        ]),
    ])


def register_shap_callbacks(app):
    @app.callback(
        [Output('shap-waterfall', 'figure'),
         Output('shap-nl-explanations', 'children'),
         Output('shap-top3', 'figure')],
        Input('btn-shap', 'n_clicks'),
        State('shap-action-id', 'value'),
        prevent_initial_call=True,
    )
    def update_shap(n, action_id):
        result = get(f'/shap/{action_id or 0}',
                    params={'prod_total': 750, 'rendement': 43, 'vapeur_hp': 200, 'anomalie_score': 0})

        if 'error' in result:
            return _ef(), html.Div(result['error'], style={'color': COLORS['accent_red']}), _ef()

        shap_vals = result.get('shap_values', {})
        shap_pcts = result.get('shap_percentages', {})
        explanations = result.get('natural_language_explanation', [])
        top3 = result.get('top_3_factors', [])

        # Waterfall
        keys = list(shap_vals.keys())
        values = list(shap_vals.values())
        bar_colors = [COLORS['accent_green'] if v >= 0 else COLORS['accent_red'] for v in values]

        fig_wf = go.Figure(go.Bar(
            x=values, y=keys, orientation='h',
            marker=dict(color=bar_colors),
            text=[f"{v:+.3f}" for v in values], textposition='outside',
            textfont=dict(color=COLORS['text_primary'], size=10),
        ))
        fig_wf.add_vline(x=0, line_color=COLORS['border'])
        fig_wf.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                            plot_bgcolor=COLORS['bg_card'],
                            margin=dict(l=0, r=0, t=0, b=0),
                            xaxis_title='Contribution SHAP')

        # NL explanations
        nl_div = html.Div([
            html.Div(exp, style={
                'backgroundColor': COLORS['bg_panel'], 'padding': '9px 12px',
                'borderRadius': '6px', 'marginBottom': '7px',
                'color': COLORS['text_primary'], 'fontSize': '13px', 'lineHeight': '1.5',
                'borderLeft': f'3px solid #a371f7',
            })
            for exp in explanations
        ] or [html.P("Lancez une analyse SHAP.", style={'color': COLORS['text_muted']})])

        # Top 3
        if top3:
            labels, vals_pct = zip(*top3)
            fig_top3 = go.Figure(go.Bar(
                x=list(vals_pct), y=list(labels), orientation='h',
                marker=dict(color=[COLORS['accent_blue'], COLORS['accent_orange'], COLORS['accent_green']]),
                text=[f"{v:.1f}%" for v in vals_pct], textposition='outside',
            ))
            fig_top3.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                                  plot_bgcolor=COLORS['bg_card'],
                                  margin=dict(l=0, r=0, t=0, b=0),
                                  xaxis_title='Contribution (%)')
        else:
            fig_top3 = _ef()

        return fig_wf, nl_div, fig_top3


def _ef():
    fig = go.Figure()
    fig.update_layout(template='plotly_dark', paper_bgcolor=COLORS['bg_card'],
                     plot_bgcolor=COLORS['bg_card'], margin=dict(l=0, r=0, t=0, b=0))
    return fig