"""Plotly figure helpers with one consistent visual system.

Colors follow the entity, never the rank (validated reference palette, light mode):
  PRIMARY  blue   - Costa Rica / total / main measure
  COMPARE  orange - the comparison line (US, régimen definitivo, ITCER, 3-mo average)
  THIRD    aqua   - a third line (Mexico on the WGI chart)
Bands and shaded periods are neutral gray. Single y-axis everywhere.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

PRIMARY, COMPARE, THIRD = "#2a78d6", "#eb6834", "#1baf7a"
TEXT, TEXT_2, GRID, BAND, SURFACE = "#0b0b0b", "#52514e", "#e8e7e3", "rgba(82,81,78,0.12)", "#ffffff"
COVID = ("2020-01-01", "2021-12-31")


def _base(fig: go.Figure, y_title: str, height: int = 300, y_suffix: str = "", legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        # Explicit left margin: automargin does not reliably reserve room for tick labels
        # and the axis title when the figure is embedded by Streamlit.
        margin=dict(l=64, r=12, t=30, b=10),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(color=TEXT_2, size=12),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="white", font_color=TEXT),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, font=dict(color=TEXT)),
        showlegend=legend,  # a single series needs no legend; the card title names it
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, ticks="outside", tickcolor=GRID, automargin=True)
    fig.update_yaxes(title=dict(text=y_title, font=dict(size=11), standoff=8), gridcolor=GRID, zeroline=False,
                     ticksuffix=y_suffix, automargin=True)
    return fig


def _clip(s: pd.Series, start, end) -> pd.Series:
    return s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]


def lines(series: list[tuple[str, pd.Series, str]], y_title: str, start, end, *, pct: bool = False,
          hover_fmt: str = ",.2f", covid: bool = False, step: bool = False, markers: bool = False,
          height: int = 300, y_range: list | None = None) -> go.Figure:
    """Line chart. `series` = [(name, Series, color)]. `pct` adds the zero line and % suffix."""
    fig = go.Figure()
    for name, s, color in series:
        s = _clip(s.dropna(), start, end)
        fig.add_trace(go.Scatter(
            x=s.index, y=s.values, name=name, mode="lines+markers" if markers else "lines",
            line=dict(color=color, width=2, shape="hv" if step else "linear"),
            marker=dict(size=8, color=color, line=dict(color=SURFACE, width=2)),
            hovertemplate=f"%{{y:{hover_fmt}}}{'%' if pct else ''}<extra>{name}</extra>",
        ))
    if covid:
        shade_covid(fig, start, end)
    if pct:
        fig.add_hline(y=0, line=dict(color=TEXT_2, width=1))
    _base(fig, y_title, height, "%" if pct else "", legend=len(series) > 1)
    if y_range:
        fig.update_yaxes(range=y_range)
    return fig


def shade_covid(fig: go.Figure, start, end) -> None:
    lo, hi = max(pd.Timestamp(COVID[0]), pd.Timestamp(start)), min(pd.Timestamp(COVID[1]), pd.Timestamp(end))
    if lo < hi:
        fig.add_vrect(x0=lo, x1=hi, fillcolor=BAND, line_width=0, layer="below",
                      annotation_text="COVID-19 (2020-21)", annotation_position="top left",
                      annotation_font=dict(size=10, color=TEXT_2))


def hband(fig: go.Figure, y0: float, y1: float, label: str) -> None:
    fig.add_hrect(y0=y0, y1=y1, fillcolor=BAND, line_width=0, layer="below",
                  annotation_text=label, annotation_position="top right",
                  annotation_font=dict(size=10, color=TEXT_2))


def change_markers(fig: go.Figure, changes: pd.Series, start, end, color: str = PRIMARY) -> None:
    c = _clip(changes, start, end)
    fig.add_trace(go.Scatter(
        x=c.index, y=c.values, mode="markers", name="Rate change",
        marker=dict(size=8, color=color, line=dict(color=SURFACE, width=2)),
        hovertemplate="Changed to %{y:.2f}%<extra></extra>",
    ))
    fig.update_layout(showlegend=True)


def bars(name: str, s: pd.Series, y_title: str, start, end, *, pct: bool = True, color: str = PRIMARY,
         covid: bool = False, height: int = 220) -> go.Figure:
    s = _clip(s.dropna(), start, end)
    fig = go.Figure(go.Bar(x=s.index, y=s.values, name=name, marker=dict(color=color, line=dict(width=0)),
                           hovertemplate=f"%{{y:,.1f}}{'%' if pct else ''}<extra>{name}</extra>"))
    if covid:
        shade_covid(fig, start, end)
    if pct:
        fig.add_hline(y=0, line=dict(color=TEXT_2, width=1))
    _base(fig, y_title, height, "%" if pct else "", legend=False)
    fig.update_layout(bargap=0.25)
    return fig
