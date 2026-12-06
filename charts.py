import plotly.graph_objects as go

DARK = "#5c1f0e"
LIGHT = "#ecc9ad"
INK = "#1c1714"
MUTED = "#7a6c5d"
GRID = "#f3ece2"
CARD = "#ffffff"
FONT = "Inter, Segoe UI, system-ui, sans-serif"
HEAT = ["#fbeee2", "#f0cfb5", "#d98a5f", "#a8461f", "#5c1f0e"]


def sparkline(values, width=120, height=34, color="#5c1f0e"):
    v = [float(x) for x in values]
    if len(v) < 5 or max(v) == min(v):
        return ""
    lo, hi = min(v), max(v)
    span = (hi - lo) or 1
    pts = [(i * width / (len(v) - 1), height - 3 - (x - lo) / span * (height - 6)) for i, x in enumerate(v)]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"0,{height} " + path + f" {width},{height}"
    lx, ly = pts[-1]
    return (f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}" aria-hidden="true">'
            f'<polygon points="{area}" fill="#f6e3d4"/>'
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.5" fill="{color}" stroke="white" stroke-width="1.5"/></svg>')


def _layout(fig, height, legend=False):
    fig.update_layout(
        height=height,
        margin=dict(l=4, r=16, t=8, b=4),
        paper_bgcolor=CARD,
        plot_bgcolor=CARD,
        font=dict(family=FONT, color=INK, size=12),
        hoverlabel=dict(bgcolor="white", bordercolor=LIGHT, font=dict(family=FONT, color=INK)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, title=None, font=dict(color=MUTED)),
        bargap=0.3,
        uniformtext=dict(minsize=9, mode="hide"),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=MUTED), title=None)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=MUTED), title=None)
    return fig


def hbar(df, label, value, hover, color=DARK, top=10, fmt="{:,.0f}"):
    df = df.head(top).iloc[::-1]
    fig = go.Figure(go.Bar(
        y=df[label], x=df[value], orientation="h",
        marker=dict(color=color, cornerradius=3),
        text=[fmt.format(v) for v in df[value]], textposition="inside", insidetextanchor="end", textangle=0,
        textfont=dict(color="white", size=11),
        customdata=df.values, hovertemplate=hover + "<extra></extra>",
    ))
    fig.update_xaxes(showticklabels=False, showgrid=False)
    return _layout(fig, max(260, 28 * len(df) + 30))


def wins_and_noms(df, label="person", top=10):
    df = df.head(top).iloc[::-1]
    custom = df[["wins", "nominations", "first_year", "last_year"]].values
    hover = "<b>%{y}</b><br>%{customdata[0]} wins from %{customdata[1]} nominations<br>%{customdata[2]}–%{customdata[3]}<extra></extra>"
    fig = go.Figure()
    fig.add_bar(y=df[label], x=df["nominations"], orientation="h", name="Nominations",
                marker=dict(color=LIGHT, cornerradius=3), customdata=custom, hovertemplate=hover,
                text=[f"{w} of {n}" for w, n in zip(df["wins"], df["nominations"])], textposition="outside",
                textangle=0, cliponaxis=False, textfont=dict(color=INK, size=11))
    fig.add_bar(y=df[label], x=df["wins"], orientation="h", name="Wins", width=0.45,
                marker=dict(color=DARK, cornerradius=3), customdata=custom, hovertemplate=hover)
    fig.update_layout(barmode="overlay")
    fig.update_xaxes(showticklabels=False, showgrid=False, range=[0, df["nominations"].max() * 1.3])
    return _layout(fig, max(280, 28 * len(df) + 60), legend=True)


def columns(x, y, hover, labels=True, color=DARK, height=280, highlight=None):
    colors = [DARK if highlight is not None and xi in highlight else color for xi in x]
    fig = go.Figure(go.Bar(
        x=x, y=y, marker=dict(color=colors, cornerradius=3),
        text=y if labels else None, textposition="inside", insidetextanchor="end",
        textfont=dict(color="white", size=11), textangle=0, hovertemplate=hover + "<extra></extra>",
    ))
    return _layout(fig, height)


def line(x, y, hover, height=280, labels_every=1):
    text = [f"{v:,.0f}" if i % labels_every == 0 else "" for i, v in enumerate(y)]
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines+markers+text", text=text, textposition="top center",
        textfont=dict(size=10, color=MUTED), line=dict(color=DARK, width=2),
        marker=dict(size=6, color=DARK, line=dict(color="white", width=1.5)),
        hovertemplate=hover + "<extra></extra>",
    ))
    fig.update_yaxes(rangemode="tozero")
    return _layout(fig, height)


def heatmap(pivot, hover, height=330):
    z = pivot.values
    fig = go.Figure(go.Heatmap(
        z=z, x=list(pivot.columns), y=list(pivot.index), colorscale=[[i / 4, c] for i, c in enumerate(HEAT)],
        text=[[("" if v != v else f"{v:,.0f}") for v in row] for row in z], texttemplate="%{text}",
        textfont=dict(size=11), xgap=3, ygap=3, showscale=False, hovertemplate=hover + "<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(side="top", showgrid=False)
    return _layout(fig, height)


def rate_bars(df, label, highlight, height=300):
    df = df.iloc[::-1]
    colors = [DARK if x == highlight else LIGHT for x in df[label]]
    text = [f"{w} of {n} ({r:.0%})" for w, n, r in zip(df["wins"], df["nominations"], df["rate"])]
    fig = go.Figure(go.Bar(
        y=df[label], x=df["rate"], orientation="h", marker=dict(color=colors, cornerradius=3),
        text=text, textposition="outside", cliponaxis=False, textfont=dict(color=INK, size=11),
        hovertemplate="<b>%{y}</b><br>%{text} won Album of the Year<extra></extra>",
    ))
    fig.update_xaxes(showticklabels=False, showgrid=False, range=[0, df["rate"].max() * 1.45])
    return _layout(fig, height)


def paired_bars(categories, first, second, names, height=280):
    fig = go.Figure()
    for values, name, color in [(first, names[0], DARK), (second, names[1], LIGHT)]:
        fig.add_bar(x=categories, y=values, name=name, marker=dict(color=color, cornerradius=3),
                    text=[f"{v:.0%}" for v in values], textposition="outside", textfont=dict(color=INK, size=12),
                    cliponaxis=False, hovertemplate="<b>%{x}</b><br>" + name + ": %{y:.0%}<extra></extra>")
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    fig.update_yaxes(tickformat=".0%", range=[0, max(max(first), max(second)) * 1.25])
    return _layout(fig, height, legend=True)


def percent_line(x, y, hover, height=260):
    fig = go.Figure(go.Scatter(
        x=x, y=y, mode="lines+markers+text", text=[f"{v:.0%}" for v in y], textposition="top center",
        textfont=dict(size=12, color=INK), line=dict(color=DARK, width=2),
        marker=dict(size=9, color=DARK, line=dict(color="white", width=2)), hovertemplate=hover + "<extra></extra>",
    ))
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return _layout(fig, height)


def actual_vs_chance(df, height=280):
    labels = [f"{k} {'category' if k == 1 else 'categories'}" for k in df["categories"]]
    fig = go.Figure()
    fig.add_bar(x=labels, y=df["actual"], name="Actually won at least one", marker=dict(color=DARK, cornerradius=3),
                text=[f"{v:.0%}" for v in df["actual"]], textposition="inside", insidetextanchor="start",
                textfont=dict(color="white", size=12), customdata=df["nights"],
                hovertemplate="<b>%{x}</b><br>Won at least one: %{y:.0%}<br>%{customdata} nominee nights<extra></extra>")
    fig.add_scatter(x=labels, y=df["chance"], name="Expected by chance", mode="markers",
                    marker=dict(symbol="line-ew", size=40, color="#c9a24b", line=dict(color="#c9a24b", width=4)),
                    hovertemplate="<b>%{x}</b><br>Expected by chance: %{y:.0%}<extra></extra>")
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return _layout(fig, height, legend=True)


COMPARE = ["#a8461f", "#2f6db5", "#b98315", "#8a4f9e"]


def career_steps(people, measure, height=380):
    fig = go.Figure()
    for p in people:
        years, values = p["years"], p[measure]
        x = [years[0]] + years + [p["last"]]
        y = [0] + values + [values[-1]]
        fig.add_scatter(x=x, y=y, mode="lines", line=dict(color=p["color"], width=2.5, shape="hv"), name=p["name"],
                        hovertemplate=f"<b>{p['name']}</b><br>%{{x}}: %{{y}} {measure} so far<extra></extra>")
        fig.add_scatter(x=[p["last"]], y=[values[-1]], mode="markers+text", text=[values[-1]], textposition="top center",
                        textfont=dict(size=12, color=INK), showlegend=False, hoverinfo="skip", cliponaxis=False,
                        marker=dict(size=9, color=p["color"], line=dict(color="white", width=2)))
    fig.update_xaxes(dtick=10, showgrid=False)
    fig.update_yaxes(title=measure.capitalize(), rangemode="tozero")
    fig = _layout(fig, height)
    fig.update_layout(margin=dict(l=8, r=12, t=40, b=8), showlegend=True,
                      legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(size=12, color=INK)))
    return fig
