"""Clean editorial Altair visualizations for clinical research presentations."""

from __future__ import annotations

import altair as alt
import pandas as pd

PALETTE = ["#0F766E", "#1D4ED8", "#D97706", "#BE123C", "#475569", "#0369A1", "#6D28D9"]


def _style_chart(chart: alt.Chart, height: int = 285) -> alt.Chart:
    return (
        chart.properties(height=height)
        .configure(background="transparent")
        .configure_view(strokeWidth=0, fill="transparent")
        .configure_axis(
            labelColor="#4B5563",
            titleColor="#111827",
            gridColor="#E5E3DC",
            domainColor="#D1CEC4",
            labelFont="Plus Jakarta Sans",
            titleFont="Plus Jakarta Sans",
            labelFontSize=12,
            titleFontSize=12,
            titleFontWeight=600,
        )
        .configure_legend(
            labelColor="#374151",
            titleColor="#111827",
            labelFont="Plus Jakarta Sans",
            titleFont="Plus Jakarta Sans",
        )
        .configure_title(color="#111827", font="Plus Jakarta Sans", fontSize=14)
    )


def donut_chart(series: pd.Series, category_title: str, height: int = 280) -> alt.Chart:
    counts = series.replace("", "Unknown").fillna("Unknown").value_counts().reset_index()
    counts.columns = ["category", "count"]
    chart = (
        alt.Chart(counts)
        .mark_arc(innerRadius=60, outerRadius=108, cornerRadius=4, stroke="#FFFFFF", strokeWidth=2)
        .encode(
            theta=alt.Theta("count:Q"),
            color=alt.Color("category:N", scale=alt.Scale(range=PALETTE), title=category_title),
            tooltip=[
                alt.Tooltip("category:N", title=category_title),
                alt.Tooltip("count:Q", title="Records"),
            ],
        )
    )
    return _style_chart(chart, height=height)


def bar_distribution(series: pd.Series, label_title: str, height: int = 280) -> alt.Chart:
    counts = series.replace("", "Unknown").fillna("Unknown").value_counts().reset_index()
    counts.columns = ["label", "count"]
    bars = (
        alt.Chart(counts)
        .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5)
        .encode(
            y=alt.Y("label:N", sort="-x", title=label_title),
            x=alt.X("count:Q", title="Count"),
            color=alt.Color("label:N", scale=alt.Scale(range=PALETTE), legend=None),
            tooltip=[alt.Tooltip("label:N", title=label_title), alt.Tooltip("count:Q", title="Count")],
        )
    )
    text = bars.mark_text(align="left", dx=6, color="#111827", fontWeight="bold").encode(text="count:Q")
    return _style_chart(bars + text, height=height)


def timeline_area_chart(years: pd.Series, height: int = 280) -> alt.Chart:
    clean = years.astype(str).str[:4]
    clean = clean[clean.str.match(r"^\d{4}$")]
    counts = clean.value_counts().sort_index().reset_index()
    counts.columns = ["year", "papers"]
    area = (
        alt.Chart(counts)
        .mark_area(
            line={"color": "#0F766E", "strokeWidth": 2.5},
            color=alt.Gradient(
                gradient="linear",
                stops=[
                    alt.GradientStop(color="rgba(15, 118, 110, 0.24)", offset=0),
                    alt.GradientStop(color="rgba(15, 118, 110, 0.02)", offset=1),
                ],
                x1=1, x2=1, y1=0, y2=1,
            ),
            point=alt.OverlayMarkDef(color="#0F766E", filled=True, size=60),
        )
        .encode(
            x=alt.X("year:O", title="Publication Year"),
            y=alt.Y("papers:Q", title="Research Papers"),
            tooltip=[alt.Tooltip("year:O", title="Year"), alt.Tooltip("papers:Q", title="Papers")],
        )
    )
    return _style_chart(area, height=height)


def method_comparison_chart(stats_df: pd.DataFrame, height: int = 290) -> alt.Chart:
    df = stats_df.reset_index()
    df["method_label"] = df["method"].str.upper()
    color_scale = alt.Scale(
        domain=["HTTP", "BROWSER", "API"],
        range=["#475569", "#1D4ED8", "#0F766E"],
    )
    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=52)
        .encode(
            x=alt.X("method_label:N", sort=["HTTP", "BROWSER", "API"], title="Access Tier"),
            y=alt.Y("success_rate:Q", scale=alt.Scale(domain=[0, 108]), title="Success Rate (%)"),
            color=alt.Color("method_label:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("method_label:N", title="Tier"),
                alt.Tooltip("success_rate:Q", title="Success Rate (%)", format=".1f"),
                alt.Tooltip("attempts:Q", title="Attempts"),
                alt.Tooltip("avg_ms:Q", title="Avg Latency (ms)"),
            ],
        )
    )
    labels = bars.mark_text(dy=-10, color="#111827", fontWeight="bold", fontSize=12).encode(
        text=alt.Text("success_rate:Q", format=".1f")
    )
    return _style_chart(bars + labels, height=height)


def latency_comparison_chart(stats_df: pd.DataFrame, height: int = 290) -> alt.Chart:
    df = stats_df.reset_index()
    df["method_label"] = df["method"].str.upper()
    color_scale = alt.Scale(
        domain=["HTTP", "BROWSER", "API"],
        range=["#475569", "#1D4ED8", "#0F766E"],
    )
    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=52)
        .encode(
            x=alt.X("method_label:N", sort=["HTTP", "BROWSER", "API"], title="Access Tier"),
            y=alt.Y("avg_ms:Q", title="Average Latency (ms)"),
            color=alt.Color("method_label:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("method_label:N", title="Tier"),
                alt.Tooltip("avg_ms:Q", title="Avg Latency (ms)"),
                alt.Tooltip("attempts:Q", title="Attempts"),
            ],
        )
    )
    labels = bars.mark_text(dy=-10, color="#111827", fontWeight="bold", fontSize=12).encode(
        text=alt.Text("avg_ms:Q", format=",.0f")
    )
    return _style_chart(bars + labels, height=height)


def domain_status_heatmap(log_df: pd.DataFrame, height: int = 290) -> alt.Chart:
    grouped = log_df.groupby(["domain", "status"]).size().reset_index(name="count")
    base = alt.Chart(grouped).encode(
        x=alt.X("status:N", title="Access Classification"),
        y=alt.Y("domain:N", title="Target Domain"),
    )
    rects = base.mark_rect(cornerRadius=4, stroke="#FFFFFF", strokeWidth=2).encode(
        color=alt.Color("count:Q", scale=alt.Scale(scheme="teals"), title="Attempts"),
        tooltip=[
            alt.Tooltip("domain:N", title="Domain"),
            alt.Tooltip("status:N", title="Outcome"),
            alt.Tooltip("count:Q", title="Attempts"),
        ],
    )
    text = base.mark_text(fontWeight="bold", fontSize=12).encode(
        text="count:Q",
        color=alt.condition(alt.datum.count > 1, alt.value("#FFFFFF"), alt.value("#111827")),
    )
    return _style_chart(rects + text, height=height)
