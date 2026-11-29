"""
views/analytics_view.py - Real-time activity graphs (BONUS), Admin only.

Built from the audit log. Charts refresh automatically every
LIVE_REFRESH_SECONDS via st.fragment(run_every=...).

Chart design: one categorical hue per role in a fixed order (validated
colour-blind-safe palette, light + dark variants), thin rounded bars, 2px
surface gaps between stacked segments, hover tooltips on every mark, a legend
for multi-series charts, and a table view for accessibility.
"""

from datetime import datetime, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import audit
import auth
import config
import ui
from components import rerun_if_session_expired
from views.common import log_view_once

ROLE_ORDER = ["admin", "doctor", "receptionist", "system"]
PALETTE = {  # validated: adjacent CVD ΔE >= 11 in both modes
    "light": {"series": ["#257de0", "#f47230", "#00b894", "#f2a600"], "surface": "#ffffff"},
    "dark": {"series": ["#338ced", "#e76624", "#00a888", "#d28e05"], "surface": "#242428"},
}
SECURITY_ACTIONS = {audit.LOGIN_FAILED, audit.LOGIN_BLOCKED, audit.ACCOUNT_LOCKED, audit.ACCESS_DENIED}


def _mode() -> str:
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:  # theme unknown (e.g. tests)
        return "light"


def _load_df() -> pd.DataFrame:
    logs = audit.get_logs()
    df = pd.DataFrame(logs, columns=["log_id", "username", "role", "action", "timestamp"])
    if df.empty:
        return df
    df["role"] = df["role"].fillna("system")
    df["username"] = df["username"].fillna("(unknown/system)")
    df["ts"] = pd.to_datetime(df["timestamp"])
    df["day"] = df["ts"].dt.strftime("%Y-%m-%d")
    return df


def _charts() -> None:
    rerun_if_session_expired()
    df = _load_df()
    if df.empty:
        st.info("No activity recorded yet.")
        return
    pal = PALETTE[_mode()]
    today = f"{datetime.now():%Y-%m-%d}"
    t = df[df["day"] == today]

    # --- headline numbers ---
    security_today = int(t["action"].isin(SECURITY_ACTIONS).sum())
    ui.kpi_strip([
        {"label": "Actions today", "value": len(t), "note": f"{len(df)} recorded in total"},
        {"label": "Successful sign-ins today", "value": int((t["action"] == audit.LOGIN).sum())},
        {"label": "Security events today", "value": security_today, "flag": security_today > 0,
         "note": "Failed, blocked or denied", "tone": "fail" if security_today else ""},
        {"label": "Active users today", "value": t.loc[t["role"] != "system", "username"].nunique()},
    ])

    # --- 1. actions per day, stacked by role (last 14 days) ---
    since = (datetime.now() - timedelta(days=13)).strftime("%Y-%m-%d")
    per_day = (df[df["day"] >= since].groupby(["day", "role"]).size()
               .reset_index(name="actions"))
    color = alt.Color("role:N", title=None,
                      scale=alt.Scale(domain=ROLE_ORDER, range=pal["series"]),
                      legend=alt.Legend(orient="top"))
    chart_day = (
        alt.Chart(per_day)
        .mark_bar(stroke=pal["surface"], strokeWidth=2, size=22)
        .encode(
            x=alt.X("day:O", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("actions:Q", title="Actions", axis=alt.Axis(grid=True, gridOpacity=0.15)),
            color=color,
            order=alt.Order("role_rank:Q"),
            tooltip=[alt.Tooltip("day:O", title="Day"), alt.Tooltip("role:N", title="Role"),
                     alt.Tooltip("actions:Q", title="Actions")],
        )
        .transform_calculate(role_rank=f"indexof({ROLE_ORDER}, datum.role)")
        .properties(height=280)
    )
    updated = f"From the audit log · updated {datetime.now():%H:%M:%S}"
    with ui.card("chart_day"):
        ui.card_header("User actions per day", "Last 14 days, stacked by role")
        st.altair_chart(ui.chart_config(chart_day), theme=None)
        st.caption(updated)

    # --- 2. actions by type  |  3. actions by user (single series, no legend) ---
    def single_bar(data, field, title):
        return (
            alt.Chart(data)
            .mark_bar(color=ui.tokens()["series"], cornerRadiusEnd=4, size=16)
            .encode(
                y=alt.Y(f"{field}:N", sort="-x", title=None),
                x=alt.X("actions:Q", title="Actions", axis=alt.Axis(grid=True, gridOpacity=0.15)),
                tooltip=[alt.Tooltip(f"{field}:N", title=field.capitalize()),
                         alt.Tooltip("actions:Q", title="Actions")],
            )
            .properties(height=max(160, 26 * len(data)))
        )

    by_type = df.groupby("action").size().reset_index(name="actions")
    by_user = df.groupby("username").size().reset_index(name="actions")
    c1, c2 = st.columns(2, gap="medium")
    with c1, ui.card("chart_type"):
        ui.card_header("Actions by type", "All time")
        st.altair_chart(ui.chart_config(single_bar(by_type, "action", "Actions by type")), theme=None)
        st.caption(updated)
    with c2, ui.card("chart_user"):
        ui.card_header("Actions by user", "All time")
        st.altair_chart(ui.chart_config(single_bar(by_user, "username", "Actions by user")), theme=None)
        st.caption(updated)

    # --- table view (accessibility / exact numbers) ---
    with st.expander("Table view of the chart data"):
        pivot = per_day.pivot_table(index="day", columns="role", values="actions",
                                    fill_value=0).reindex(columns=[r for r in ROLE_ORDER if r in per_day["role"].unique()])
        st.dataframe(pivot, width="stretch")


@st.fragment(run_every=config.LIVE_REFRESH_SECONDS)
def _live_charts() -> None:
    _charts()


def render(user: dict) -> None:
    auth.require_permission(user, "view_analytics")
    ui.page_header("Analytics", "Real-time activity from the audit log: who is using the system, how, and any security events.",
                   ui.badge("run", "Live") if st.session_state.get("live_toggle", True) else ui.badge("neutral", "Paused"))
    log_view_once(user, "admin_analytics", "Viewed activity analytics")
    live = st.toggle(f"Live refresh (every {config.LIVE_REFRESH_SECONDS} s)", value=True, key="live_toggle")
    if live:
        _live_charts()
    else:
        _charts()
