import math
import dash
from dash import html, dcc, Input, Output, State
import plotly.graph_objects as go
from utils.styles import COLORS, card_style
from utils.api_client import get
import dash_svg as svg


# Mapping variable → label court
VAR_LABELS = {
    'gta1_adm_debit': 'GTA1\nAdm.',
    'gta1_energie_mwh': 'GTA1\nÉnergie',
    'gta1_rendement_moy': 'GTA1\nRend.',
    'gta3_adm_debit': 'GTA3\nAdm.',
    'gta3_energie_mwh': 'GTA3\nÉnergie',
    'gta3_rendement_moy': 'GTA3\nRend.',
    'prod_total_mwh': 'Prod.\nTotale',
    'vapeur_hp_adm': 'Vapeur\nHP',
    'vapeur_mp_soutir': 'Vapeur\nMP',
}

NODE_COLORS = {
    'gta1_adm_debit': '#1f6feb',
    'gta1_energie_mwh': '#3fb950',
    'gta1_rendement_moy': '#d29922',
    'gta3_adm_debit': '#39c5cf',
    'gta3_energie_mwh': '#a371f7',
    'gta3_rendement_moy': '#f0883e',
    'prod_total_mwh': '#f85149',
    'vapeur_hp_adm': '#ff7b72',
    'vapeur_mp_soutir': '#ffa657',
}


def layout_pcmci():
    return html.Div([
        html.Div(style=card_style, children=[
            html.Div(style={'display': 'flex', 'alignItems': 'center', 'justifyContent': 'space-between',
                           'flexWrap': 'wrap', 'gap': '12px'}, children=[
                html.Div([
                    html.H5("🕸️ DAG Causal Temporel — PCMCI / Granger",
                            style={'color': COLORS['text_primary'], 'margin': 0}),
                    html.P("Relations causales entre variables GTA avec délais τ=1,2,3 mois (p < 0.05)",
                           style={'color': COLORS['text_muted'], 'fontSize': '12px', 'margin': '4px 0 0'}),
                ]),
                html.Button("🔬 Analyser PCMCI", id='btn-pcmci', n_clicks=0, style={
                    'backgroundColor': COLORS['accent_blue'], 'color': 'white',
                    'border': 'none', 'padding': '8px 18px', 'borderRadius': '6px',
                    'cursor': 'pointer', 'fontWeight': '600', 'fontSize': '13px',
                }),
            ]),
        ]),

        html.Div(style={'display': 'grid', 'gridTemplateColumns': '2fr 1fr', 'gap': '16px'}, children=[
            # SVG DAG
            html.Div(style=card_style, children=[
                dcc.Loading(
                    html.Div(id='dag-svg-container', style={'minHeight': '500px'}),
                    color=COLORS['accent_blue'],
                ),
            ]),

            # Info panel
            html.Div([
                html.Div(style=card_style, children=[
                    html.H6("📋 Liens Causaux Significatifs", style={'color': COLORS['text_primary']}),
                    html.Div(id='pcmci-links-list'),
                ]),
                html.Div(style=card_style, children=[
                    html.H6("⚙️ Paramètres", style={'color': COLORS['text_primary']}),
                    _param_row("Méthode", "PCMCI + Granger"),
                    _param_row("Seuil α", "0.05", COLORS['accent_green']),
                    _param_row("Délai max τ", "3 mois"),
                    _param_row("Variables", "9 clés GTA"),
                ]),
                html.Div(style=card_style, children=[
                    html.H6("📖 Légende", style={'color': COLORS['text_primary']}),
                    html.Div([
                        _legend_item(COLORS['accent_green'], "Lien positif (τ=1)"),
                        _legend_item(COLORS['accent_red'], "Lien négatif"),
                        _legend_item(COLORS['accent_yellow'], "Lien τ=2"),
                        _legend_item(COLORS['accent_cyan'], "Lien τ=3"),
                    ]),
                ]),
            ]),
        ]),

        # Store
        dcc.Store(id='pcmci-result-store'),
    ])


def _build_dag_svg(result: dict) -> html.Div:
    links = result.get('links', [])
    variables = result.get('variables', list(VAR_LABELS.keys())[:9])
    method = result.get('method', 'PCMCI')
    n_obs = result.get('n_observations', 0)

    n = len(variables)
    cx, cy, r = 500, 280, 200

    # Positions en ellipse
    positions = {}
    for i, var in enumerate(variables):
        angle = 2 * math.pi * i / n - math.pi / 2
        positions[var] = (
            cx + r * 1.1 * math.cos(angle),
            cy + r * 0.75 * math.sin(angle),
        )

    lag_colors = {1: '#3fb950', 2: '#d29922', 3: '#39c5cf'}

    children = [
        # Defs
        svg.Defs([
            svg.Marker(id=f'arrow-{lag}', markerWidth='10', markerHeight='7',
                        refX='9', refY='3.5', orient='auto', children=[
                svg.Polygon(points='0 0, 10 3.5, 0 7',
                             style={'fill': lag_colors.get(lag, '#e6edf3')}),
            ])
            for lag in [1, 2, 3]
        ]),
        svg.Defs([
            svg.Filter(id='node-glow', children=[
                svg.FeGaussianBlur(stdDeviation='4', result='coloredBlur'),
                svg.FeMerge(children=[
                    svg.FeMergeNode(**{'in': 'coloredBlur'}),
                    svg.FeMergeNode(**{'in': 'SourceGraphic'}),
                ]),
            ]),
        ]),

        # Background
        svg.Rect(x='0', y='0', width='1000', height='560',
                  fill='#0d1117', rx='8'),

        # Title
        svg.Text(f"{method} | n={n_obs} obs.", x='500', y='22',
                  textAnchor='middle', fill='#8b949e', fontSize='11', fontFamily='monospace'),
    ]

    # Draw edges first (behind nodes)
    for link in links:
        src = link.get('source')
        tgt = link.get('target')
        lag = link.get('lag', 1)
        strength = link.get('strength', 0)
        p_val = link.get('p_value', 0.05)

        if src not in positions or tgt not in positions:
            continue

        x1, y1 = positions[src]
        x2, y2 = positions[tgt]

        # Curve offset for bidirectional links
        dx, dy = x2 - x1, y2 - y1
        length = math.sqrt(dx * dx + dy * dy) + 1e-6
        mx = (x1 + x2) / 2 - dy / length * 30
        my = (y1 + y2) / 2 + dx / length * 30

        color = lag_colors.get(lag, '#e6edf3')
        width = max(1.5, abs(strength) * 6)

        children.append(svg.Path(
            d=f'M{x1:.0f},{y1:.0f} Q{mx:.0f},{my:.0f} {x2:.0f},{y2:.0f}',
            fill='none',
            stroke=color,
            strokeWidth=str(width),
            strokeOpacity='0.75',
            markerEnd=f'url(#arrow-{lag})',
        ))

        # Label on edge
        lx, ly = (x1 + mx * 2 + x2) / 4, (y1 + my * 2 + y2) / 4
        children.append(svg.Rect(x=str(lx - 18), y=str(ly - 9), width='36', height='14',
                                   rx='3', fill='#161b22', stroke=color, strokeWidth='0.5'))
        children.append(svg.Text(f'τ={lag}|p={p_val:.2f}', x=str(lx), y=str(ly + 1),
                                   textAnchor='middle', fill=color,
                                   fontSize='7', fontFamily='monospace'))

    # Draw nodes
    for var in variables:
        if var not in positions:
            continue
        vx, vy = positions[var]
        node_color = NODE_COLORS.get(var, COLORS['accent_blue'])
        label = VAR_LABELS.get(var, var[:12])
        lines = label.split('\n')

        children.extend([
            # Node circle
            svg.Circle(
                cx=str(vx), cy=str(vy), r='42',
                fill=node_color, opacity='0.15',
            ),
            svg.Circle(cx=str(vx), cy=str(vy), r='38',
                        fill='#161b22', stroke=node_color, strokeWidth='2.5',),
            svg.Circle(cx=str(vx), cy=str(vy), r='32',
                        fill='#0d1117', stroke=node_color, strokeWidth='1', strokeOpacity='0.4'),
        ])

        # Label lines
        n_lines = len(lines)
        for li, line in enumerate(lines):
            y_offset = -5 * (n_lines - 1) / 2 + li * 12
            children.append(svg.Text(
                line, x=str(vx), y=str(vy + y_offset + 4),
                textAnchor='middle', fill=node_color,
                fontSize='9', fontWeight='bold', fontFamily='monospace',
            ))

    return html.Div(
        svg.Svg(viewBox='0 0 1000 560', style={'width': '100%', 'height': 'auto'}, children=children),
        style={'backgroundColor': '#0d1117', 'borderRadius': '8px', 'padding': '8px'},
    )


def _param_row(label, value, color=None):
    return html.Div(style={'display': 'flex', 'justifyContent': 'space-between',
                           'borderBottom': f'1px solid {COLORS["border"]}',
                           'padding': '6px 0', 'fontSize': '13px'}, children=[
        html.Span(label, style={'color': COLORS['text_muted']}),
        html.Span(value, style={'color': color or COLORS['text_primary'], 'fontWeight': '600'}),
    ])


def _legend_item(color, label):
    return html.Div(style={'display': 'flex', 'alignItems': 'center', 'gap': '8px',
                           'marginBottom': '6px'}, children=[
        html.Div(style={'width': '30px', 'height': '3px', 'backgroundColor': color,
                        'borderRadius': '2px'}),
        html.Span(label, style={'color': COLORS['text_muted'], 'fontSize': '12px'}),
    ])


def register_pcmci_callbacks(app):
    @app.callback(
        [Output('dag-svg-container', 'children'),
         Output('pcmci-links-list', 'children'),
         Output('pcmci-result-store', 'data')],
        Input('btn-pcmci', 'n_clicks'),
        prevent_initial_call=True,
    )
    def run_pcmci(n):
        result = get('/causal-graph')

        if 'error' in result:
            return (
                html.Div(result['error'], style={'color': COLORS['accent_red'], 'padding': '20px'}),
                html.Div(),
                {},
            )

        # Build SVG
        svg_div = _build_dag_svg(result)

        # Build links list
        links = result.get('links', [])
        if not links:
            links_div = html.P("Aucun lien significatif détecté.", style={'color': COLORS['text_muted']})
        else:
            lag_colors = {1: COLORS['accent_green'], 2: COLORS['accent_yellow'], 3: COLORS['accent_cyan']}
            items = []
            for link in links[:12]:
                lag = link.get('lag', 1)
                c = lag_colors.get(lag, COLORS['text_primary'])
                items.append(html.Div(style={
                    'borderLeft': f'3px solid {c}',
                    'paddingLeft': '8px', 'marginBottom': '6px',
                    'backgroundColor': COLORS['bg_panel'], 'padding': '6px 8px',
                    'borderRadius': '0 4px 4px 0',
                }, children=[
                    html.Span(f"{link['source'][:14]} ", style={'color': c, 'fontSize': '11px'}),
                    html.Span(f"→ τ={lag} →", style={'color': COLORS['text_muted'], 'fontSize': '10px'}),
                    html.Span(f" {link['target'][:14]}", style={'color': c, 'fontSize': '11px'}),
                    html.Br(),
                    html.Span(f"p={link['p_value']:.3f} | f={link['strength']:.3f}",
                             style={'color': COLORS['text_muted'], 'fontSize': '9px'}),
                ]))
            links_div = html.Div(items)

        return svg_div, links_div, result