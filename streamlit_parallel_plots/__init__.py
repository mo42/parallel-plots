"""parallel-plots as a Streamlit component.

    import streamlit as st
    from streamlit_parallel_plots import parallel_plots

    selected = parallel_plots(df, noun=("plant", "plants"))
    st.write(f"{len(selected)} selected")

The DataFrame is sent to the browser as records; column types are inferred
there (numbers, ISO dates, ``{lat, lon}`` locations, strings and lists of
strings as categories). The function returns the rows that pass the filters
the viewer set, as a slice of the DataFrame you passed in.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd
import streamlit.components.v1 as components

__all__ = ["parallel_plots"]

_FRONTEND = Path(__file__).parent / "frontend"
_REPO = Path(__file__).parent.parent
# Library files the frontend loads. In a wheel they are packaged into
# frontend/ (see pyproject.toml); in a checkout they are copied there from the
# repository root, because Streamlit does not serve files outside the
# component's folder (symlinks included).
_ASSETS = {
    "parallel-plots.js": "parallel-plots.js",
    "parallel-plots.css": "parallel-plots.css",
    "parallel-plots-world.js": "parallel-plots-world.js",
    "d3.min.js": "vendor/d3.min.js",
}


def _sync_assets() -> None:
    for name, source in _ASSETS.items():
        src, dst = _REPO / source, _FRONTEND / name
        if src.exists() and (not dst.exists() or src.stat().st_mtime > dst.stat().st_mtime):
            shutil.copy2(src, dst)


_sync_assets()
_component = components.declare_component("parallel_plots", path=str(_FRONTEND))

_UNSET: Any = object()
_DESIGNS = ("hybrid", "lines", "ribbons", "bundled", "adaptive")


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Rows as JSON-safe dicts: dates as ISO strings, NaN/NaT as null."""
    frame = df.copy()
    frame.columns = [str(c) for c in frame.columns]
    # Pure dates (midnight everywhere) as 'YYYY-MM-DD', the rest as full ISO.
    for col in frame.columns:
        s = frame[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            values = s.dt.tz_convert("UTC") if s.dt.tz is not None else s
            fmt = "%Y-%m-%d" if (values.dropna() == values.dropna().dt.normalize()).all() else "%Y-%m-%dT%H:%M:%S"
            if s.dt.tz is not None and fmt != "%Y-%m-%d":
                fmt += "Z"
            frame[col] = values.dt.strftime(fmt).where(s.notna(), None)
    return json.loads(frame.to_json(orient="records", date_format="iso", default_handler=str))


def parallel_plots(
    data: pd.DataFrame,
    *,
    dimensions: Sequence[Mapping[str, Any]] | None = None,
    active: Iterable[str] | None = None,
    color_by: str | None = _UNSET,
    design: str = "hybrid",
    design_selector: bool = False,
    max_categories: int = 10,
    segment_order: str = "crossings",
    projection: str = "equirectangular",
    describe: str | None = None,
    noun: tuple[str, str] | None = None,
    use_theme: bool = True,
    key: str | None = None,
) -> pd.DataFrame:
    """Show ``data`` as parallel plots and return the rows the viewer selected.

    Parameters
    ----------
    data : DataFrame
        One row per item. Columns of lists are sets (a row counts in each
        value); dicts with ``lat`` and ``lon`` are locations.
    dimensions : list of dict, optional
        Band definitions, e.g. ``{"key": "value", "label": "Value (€)",
        "type": "number", "scale": "symlog"}``. Inferred when omitted. Keys
        are ``key``, ``label``, ``type`` ('categorical', 'number', 'date',
        'geo'), ``separator``, ``scale``, ``display`` and ``projection``.
    active : list of str, optional
        Columns shown at first, top to bottom (default: all inferred).
    color_by : str or None, optional
        Column that colours the rows; ``None`` for no colours. Defaults to
        the first categorical column.
    design : str
        'hybrid', 'lines', 'ribbons', 'bundled' or 'adaptive'.
    design_selector : bool
        Show a menu to switch designs.
    max_categories : int
        Rarer categories are merged into *Other*.
    segment_order : str
        'crossings' or 'size'.
    projection : str
        'equirectangular' or 'equalEarth', for maps.
    describe : str, optional
        Column used as the tooltip heading (default: label, name, title or
        description, if present).
    noun : (str, str), optional
        Singular and plural, used in texts ("Showing 12 of 30 plants").
    use_theme : bool
        Follow the app's Streamlit theme (colours and font).
    key : str, optional
        Widget key. Set it when the same data is shown twice.

    Returns
    -------
    DataFrame
        The rows of ``data`` passing all filters (all rows while there are
        none), with the original index.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError(f"data must be a pandas DataFrame, not {type(data).__name__}")
    if design not in _DESIGNS:
        raise ValueError(f"design must be one of {_DESIGNS}, not {design!r}")

    items = _records(data)
    payload = json.dumps(items, separators=(",", ":"))
    options: dict[str, Any] = {
        "design": design,
        "designSelector": design_selector,
        "maxCategories": max_categories,
        "segmentOrder": segment_order,
        "projection": projection,
    }
    if dimensions is not None:
        options["dimensions"] = [dict(d) for d in dimensions]
    if active is not None:
        options["active"] = list(active)
    if color_by is not _UNSET:
        options["colorBy"] = color_by
    if noun is not None:
        options["noun"] = list(noun)

    value = _component(
        items=payload,
        # Lets the frontend skip re-reading unchanged data on reruns.
        items_hash=hashlib.sha1(payload.encode()).hexdigest(),
        options=options,
        describe=describe,
        use_theme=use_theme,
        key=key,
        default=None,
    )
    if not value or not value.get("hasFilters"):
        return data
    positions = [p for p in value.get("selected", []) if 0 <= p < len(data)]
    return data.iloc[positions]
