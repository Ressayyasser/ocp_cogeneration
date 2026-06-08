from dash import html
from utils.styles import COLORS


def create_header():
    return html.Div(
        style={
            'backgroundColor': COLORS['bg_card'],
            'borderBottom': f'1px solid {COLORS["border"]}',
            'padding': '12px 24px',
            'display': 'flex',
            'alignItems': 'center',
            'justifyContent': 'space-between',
            'position': 'sticky',
            'top': 0,
            'zIndex': 1000,
        },
        children=[
            html.Div([
                html.Span("⚡", style={'fontSize': '22px', 'marginRight': '10px'}),
                html.Span(
                    "OCP DPSC — Digital Twin Cogénération",
                    style={'color': COLORS['text_primary'], 'fontSize': '17px', 'fontWeight': '700'},
                ),
                html.Span(
                    " | Centrale Thermo-Électrique Jorf Lasfar",
                    style={'color': COLORS['text_muted'], 'fontSize': '13px', 'marginLeft': '8px'},
                ),
            ]),
            html.Div([
                html.Span("● SYSTÈME EN LIGNE", style={
                    'color': COLORS['accent_green'],
                    'fontSize': '11px',
                    'fontWeight': '700',
                    'letterSpacing': '1.5px',
                }),
            ]),
        ],
    )