"""
Big Mac dashboard (Streamlit).

Run locally / in Codespaces:
    pip install -r requirements.txt
    streamlit run dashboard.py

Tabs 1, 2 and 4 embed the team's own pages:
    task1_work_minutes.py                -> task1_work_minutes.html
    task3_alt_B_select.py                -> task3_alt_B_select.html
    task4_currency_valuation_diverging_area.py -> task4_currency_valuation_diverging_area.html
If an HTML file is missing, its script is run once to create it.
"""

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Big Mac Index – Real Purchasing Power", layout="wide")

HERE = Path(__file__).parent
DATA = HERE / "data" / "processed" / "bigmac_clean.csv"
TITLE_GREEN = "#1B5E20"
REGION_COLORS = {          # categorical hues, fixed order (identity channel)
    "Asia": "#2a78d6",
    "Europe": "#eb6834",
    "Americas": "#1baf7a",
    "Africa": "#eda100",
    "Oceania": "#e87ba4",
}
LINE_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
EMERALD = [[0.00, "#F5FFFA"], [0.25, "#C8E6C9"], [0.50, "#66BB6A"], [0.75, "#1B5E20"], [1.00, "#013220"]]
FX_MIN, FX_MAX = -30, 60


# ---------------------------------------------------------------- data
@st.cache_data
def load() -> pd.DataFrame:
    df = pd.read_csv(DATA, parse_dates=["date"])

    # South Africa 2016-2017: wrong hourly wage in source (ILO) -> missing
    bad = (df["name"] == "South Africa") & df["date"].between("2016-01-01", "2017-07-01")
    df.loc[bad, ["hourly_wage", "minutes_work_avg_wage"]] = np.nan

    # one reading per country per year (last of the year) - dates are not aligned across countries
    panel = (
        df.sort_values("date")
        .groupby(["iso_a3", "year"], as_index=False)
        .last()
        .sort_values(["iso_a3", "year"])
    )

    # year-over-year changes, only between consecutive years
    g = panel.groupby("iso_a3")
    consecutive = (panel["year"] - g["year"].shift()) == 1
    panel["bigmac_infl"] = np.where(consecutive, (panel["local_price"] / g["local_price"].shift() - 1) * 100, np.nan)
    panel["fx_change"] = np.where(consecutive, (panel["dollar_ex"] / g["dollar_ex"].shift() - 1) * 100, np.nan)

    # currency redenominations look like a >50% drop -> not real deflation
    redenom = (panel["bigmac_infl"] < -50) | (panel["fx_change"] < -50)
    panel.loc[redenom, ["bigmac_infl", "fx_change"]] = np.nan
    return panel.reset_index(drop=True)


def fx_scale():
    mid = (0 - FX_MIN) / (FX_MAX - FX_MIN)          # white exactly at 0% change
    return [[0.0, "#2166AC"], [mid / 2, "#92C5DE"], [mid, "#F7F7F7"],
            [mid + (1 - mid) * 0.35, "#F4A582"], [1.0, "#B2182B"]]


def style(fig, height=600):
    fig.update_layout(plot_bgcolor="white", height=height, margin=dict(l=20, r=20, t=30, b=30),
                      font=dict(family="Arial"))
    fig.update_xaxes(gridcolor="#EEEEEE")
    fig.update_yaxes(gridcolor="#EEEEEE")
    return fig


@st.cache_data(show_spinner="Building chart…")
def team_page(script: str, html_name: str) -> str:
    """Return the team's HTML page as-is; run its script once if the HTML does not exist yet."""
    path = HERE / html_name
    if not path.exists():
        # BROWSER=true -> the script's webbrowser.open() does nothing on the server
        subprocess.run([sys.executable, str(HERE / script)], cwd=HERE, check=True,
                       env={**os.environ, "BROWSER": "true"})
    return path.read_text(encoding="utf-8")


def year_picker(years, key, preferred=2020):
    years = sorted(int(y) for y in years)
    default = preferred if preferred in years else years[-1]
    return st.select_slider("Year", options=years, value=default, key=key)


panel = load()

# ---------------------------------------------------------------- sidebar filters (shared by all tabs)
st.sidebar.header("Filters")
regions = sorted(panel["region"].dropna().unique())
sel_regions = st.sidebar.multiselect("Region", regions, default=regions)
countries_in = sorted(panel.loc[panel["region"].isin(sel_regions), "name"].unique())
sel_countries = st.sidebar.multiselect("Countries (empty = all in the selected regions)", countries_in)

data = panel[panel["region"].isin(sel_regions)]
if sel_countries:
    data = data[data["name"].isin(sel_countries)]

st.sidebar.caption("Data: The Economist Big Mac Index; wages OECD / ILO; inflation, GDP, population World Bank.")

# ---------------------------------------------------------------- header
st.markdown(f"<h1 style='text-align:center;color:{TITLE_GREEN};'>The Big Mac Index: What Does a Burger Really Cost?</h1>",
            unsafe_allow_html=True)
st.markdown("<p style='text-align:center;color:#666;'>73 countries · 2000–2026 · prices, wages, inflation and currencies</p>",
            unsafe_allow_html=True)

t1, t2, t3, t4 = st.tabs([
    "1 · Work minutes per country",
    "2 · Big Mac price vs. inflation",
    "3 · Wealth vs. cost for workers",
    "4 · Currency valuation",
])

# ---------------------------------------------------------------- tab 1: team page (task1_work_minutes.py)
with t1:
    st.caption("Choose countries on the left of the chart and press Play to run through the years. "
               "The sidebar filters do not apply here.")
    components.html(team_page("task1_work_minutes.py", "task1_work_minutes.html"),
                    height=1500, scrolling=True)

# ---------------------------------------------------------------- tab 2: team page (as-is)
with t2:
    st.caption("This tab shows the team's own page (task3_alt_B_select.py). "
               "It has its own country selector; the sidebar filters do not apply here.")
    components.html(team_page("task3_alt_B_select.py", "task3_alt_B_select.html"),
                    height=980, scrolling=True)

# ---------------------------------------------------------------- tab 3: wealth vs worker cost
with t3:
    st.subheader("Are richer countries 'cheaper' for their workers — and who breaks the pattern?")
    w3 = data.dropna(subset=["gdp_per_capita", "minutes_work_avg_wage"])
    if w3.empty:
        st.info("No data for this selection.")
    else:
        c1, c2 = st.columns([3, 1])
        with c1:
            year3 = year_picker(w3["year"].unique(), key="y3")
        with c2:
            n_out = st.slider("Label outliers", 0, 10, 5, key="nout")
        s = w3[w3["year"] == year3].copy()
        fig = px.scatter(
            s, x="gdp_per_capita", y="minutes_work_avg_wage", color="region", color_discrete_map=REGION_COLORS,
            log_x=True, log_y=True, hover_name="name",
            hover_data={"gdp_per_capita": ":,.0f", "minutes_work_avg_wage": ":.1f", "region": False},
            labels={"gdp_per_capita": "GDP per capita (USD, log)", "minutes_work_avg_wage": "Work minutes (log)",
                    "region": "Region"},
        )
        fig.update_traces(marker=dict(size=11, line=dict(width=0.8, color="white")))
        if len(s) >= 5:
            lx, ly = np.log10(s["gdp_per_capita"]), np.log10(s["minutes_work_avg_wage"])
            b, a = np.polyfit(lx, ly, 1)
            s["resid"] = ly - (a + b * lx)
            xs = np.logspace(lx.min(), lx.max(), 50)
            fig.add_trace(go.Scatter(x=xs, y=10 ** (a + b * np.log10(xs)), mode="lines", name="Trend (log-log fit)",
                                     line=dict(color="#888888", dash="dash"), hoverinfo="skip"))
            for _, r in s.reindex(s["resid"].abs().sort_values(ascending=False).index).head(n_out).iterrows():
                fig.add_annotation(x=np.log10(r["gdp_per_capita"]), y=np.log10(r["minutes_work_avg_wage"]),
                                   text=r["name"], showarrow=True, arrowhead=0, ax=25, ay=-22, font=dict(size=11))
            st.caption(f"Slope of the fit: {b:.2f}. Above the line = more expensive for workers than expected for that "
                       "income level; below = cheaper. Labelled countries deviate most from the trend.")
        style(fig, height=620)
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------- tab 4: team page (as-is)
with t4:
    st.caption("This tab shows the team's own page (task4_currency_valuation_diverging_area.py). "
               "It has its own country selector; the sidebar filters do not apply here.")
    components.html(team_page("task4_currency_valuation_diverging_area.py",
                              "task4_currency_valuation_diverging_area.html"),
                    height=1400, scrolling=True)
