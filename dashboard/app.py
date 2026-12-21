"""Zippto Night Owl — dashboard (Day 1 placeholder).

Real metrics, filters and drill-down arrive in the following days.
This page only exists so the live link is up and working from day one.
"""
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

st.title("Zippto Night Owl")
st.subheader("Are late-night orders making or losing money?")

st.markdown(
    """
    Zippto launched midnight–4 AM delivery in four cities eight weeks ago.
    This dashboard will show **orders, GMV, AOV, contribution margin per order,
    repeat rate and on-time %**, sliced by **city, hour band, week and
    experiment group**, with drill-down.

    **Status: Day 1 — placeholder.** Numbers and filters are being built over
    the next days; this URL stays live and updates in place.
    """
)

st.info("~340k orders · 16 weeks · 4 cities · night = 00:00–04:00 IST · since launch = 28 Sep 2026")
