"""
Split-color US state borders for the choropleth map: each shared edge is drawn twice,
offset toward each state so half the line uses that state's party-control color.
"""
from __future__ import annotations

import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parent
US_STATES_GEOJSON = ROOT / "data" / "us_states.geojson"

# Degrees in lon/lat — offset each half of a border toward its state's interior.
HALF_BORDER_WIDTH_DEG = 0.07
EDGE_PRECISION = 4
DEFAULT_BORDER_COLOR = "#d1d5db"


def _edge_key(p0: tuple[float, float], p1: tuple[float, float]) -> tuple:
    a = (round(p0[0], EDGE_PRECISION), round(p0[1], EDGE_PRECISION))
    b = (round(p1[0], EDGE_PRECISION), round(p1[1], EDGE_PRECISION))
    return (a, b) if a < b else (b, a)


def _exterior_rings(geometry: dict):
    gtype = geometry["type"]
    coords = geometry["coordinates"]
    if gtype == "Polygon":
        yield coords[0]
    elif gtype == "MultiPolygon":
        for poly in coords:
            yield poly[0]


def _offset_segment(
    p0: tuple[float, float],
    p1: tuple[float, float],
    toward: tuple[float, float],
    half_width: float,
) -> tuple[tuple[float, float], tuple[float, float]]:
    p0a = np.array(p0, dtype=float)
    p1a = np.array(p1, dtype=float)
    mid = (p0a + p1a) / 2
    tangent = p1a - p0a
    norm = float(np.linalg.norm(tangent))
    if norm < 1e-12:
        return (float(p0a[0]), float(p0a[1])), (float(p1a[0]), float(p1a[1]))
    tangent /= norm
    normal = np.array([-tangent[1], tangent[0]])
    to_target = np.array(toward, dtype=float) - mid
    if float(np.dot(normal, to_target)) < 0:
        normal = -normal
    offset = normal * half_width
    o0 = p0a + offset
    o1 = p1a + offset
    return (float(o0[0]), float(o0[1])), (float(o1[0]), float(o1[1]))


@lru_cache(maxsize=1)
def _border_half_edges(name_to_stusps: tuple[tuple[str, str], ...]) -> tuple[
    dict[str, tuple[float, float]],
    tuple[tuple[str, tuple[float, float], tuple[float, float]], ...],
]:
    """Cached topology: centroids and (state, p0, p1) half-edges for every border segment."""
    lookup = dict(name_to_stusps)
    with US_STATES_GEOJSON.open(encoding="utf-8") as f:
        geojson = json.load(f)

    centroids: dict[str, tuple[float, float]] = {}
    edge_states: dict[tuple, set[str]] = defaultdict(set)
    edge_coords: dict[tuple, tuple[tuple[float, float], tuple[float, float]]] = {}

    for feature in geojson["features"]:
        name = feature["properties"].get("name", "")
        code = lookup.get(name)
        if not code:
            continue
        all_pts: list[tuple[float, float]] = []
        for ring in _exterior_rings(feature["geometry"]):
            for lon, lat in ring:
                all_pts.append((float(lon), float(lat)))
            for i in range(len(ring) - 1):
                p0 = (float(ring[i][0]), float(ring[i][1]))
                p1 = (float(ring[i + 1][0]), float(ring[i + 1][1]))
                ek = _edge_key(p0, p1)
                edge_states[ek].add(code)
                edge_coords[ek] = (p0, p1)
        if all_pts:
            mean = np.mean(np.array(all_pts), axis=0)
            centroids[code] = (float(mean[0]), float(mean[1]))

    half_edges: list[tuple[str, tuple[float, float], tuple[float, float]]] = []
    for ek, states in edge_states.items():
        p0, p1 = edge_coords[ek]
        if len(states) == 2:
            a, b = sorted(states)
            half_edges.append((a, p0, p1))
            half_edges.append((b, p0, p1))
        elif len(states) == 1:
            (only,) = tuple(states)
            half_edges.append((only, p0, p1))

    return centroids, tuple(half_edges)


def add_split_party_borders(
    fig: go.Figure,
    party_by_stusps: dict[str, str],
    party_color_for_label: Callable[[object], str | None],
    *,
    name_to_stusps: dict[str, str],
) -> None:
    """Overlay geo line traces: each border half uses that state's party color."""
    if not party_by_stusps or not name_to_stusps:
        return

    centroids, half_edges = _border_half_edges(tuple(sorted(name_to_stusps.items())))
    segments_by_color: dict[str, list[float]] = defaultdict(lambda: [[], []])

    for state, p0, p1 in half_edges:
        if state not in party_by_stusps:
            continue
        toward = centroids.get(state)
        if not toward:
            continue
        o0, o1 = _offset_segment(p0, p1, toward, HALF_BORDER_WIDTH_DEG)
        color = party_color_for_label(party_by_stusps.get(state)) or DEFAULT_BORDER_COLOR
        bucket = segments_by_color[color]
        bucket[0].extend([o0[0], o1[0], None])
        bucket[1].extend([o0[1], o1[1], None])

    for color, (lons, lats) in segments_by_color.items():
        fig.add_trace(
            go.Scattergeo(
                lon=lons,
                lat=lats,
                mode="lines",
                line=dict(width=2, color=color),
                hoverinfo="skip",
                showlegend=False,
            )
        )
