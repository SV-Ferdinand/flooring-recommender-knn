"""Streamlit caches, kept out of app.py so they are decorated once, not on every rerun.

Underscored arguments are not part of the cache key: they are the catalogue and
scaler, which only change with a new deployment.
"""

import plotly.express as px
import streamlit as st

from src import recommender as engine

@st.cache_data(max_entries=128, show_spinner=False)
def cached_recommend(_df, _scaler, **params):
    """Every recommendation setting is in `params`, and so in the cache key."""
    return engine.recommend(df=_df, scaler=_scaler, **params)


@st.cache_resource(max_entries=32, show_spinner=False)
def knn_map(_df, target_price):
    """Shared between reruns and sessions, so callers must not modify the figure."""
    fig = px.scatter(_df, x="Total_Biaya_m2", y="M", hover_name="Nama_Material",
                     color_discrete_sequence=["#A4553A"],
                     labels={"Total_Biaya_m2": "Biaya per m²", "M": "Perawatan"})
    fig.add_vline(x=target_price, line_dash="dash", annotation_text="Target")
    return fig
