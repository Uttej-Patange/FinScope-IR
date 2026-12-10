"""Shared Plotly charts using the application palette."""
import plotly.express as px
import plotly.graph_objects as go

NAVY, BLUE, GREEN, AMBER, RED = (
    "#172C49", "#3478F6", "#16A36A", "#D99A22", "#DC4C4C")
SERIES = [BLUE, NAVY, "#7AA7F9", "#64748B", GREEN, AMBER]
# The same concept keeps the same colour on every page.
CONCEPT_COLOURS = {"BST": NAVY, "B-Tree": BLUE, "Biword": AMBER,
                   "Positional": GREEN, "Stemming": NAVY,
                   "Lemmatization": BLUE}


def _style(fig, title, height=360):
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#202938")),
        font=dict(family="Inter, sans-serif", size=12, color="#202938"),
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF", height=height,
        margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", y=-0.2))
    fig.update_xaxes(showgrid=False, linecolor="#E2E8F0")
    fig.update_yaxes(gridcolor="#F1F5F9", linecolor="#E2E8F0",
                     rangemode="tozero")
    return fig


def doughnut(labels, values, title):
    fig = go.Figure(go.Pie(labels=labels, values=values, hole=0.55,
                           marker=dict(colors=SERIES),
                           textinfo="label+value",
                           hovertemplate="%{label}: %{value} "
                                         "(%{percent})<extra></extra>"))
    return _style(fig, title)


def bar(df, x, y, title, x_title, y_title, color=None):
    fig = px.bar(df, x=x, y=y, color=color, text_auto=".3s",
                 color_discrete_sequence=SERIES,
                 color_discrete_map=CONCEPT_COLOURS)
    fig.update_layout(xaxis_title=x_title, yaxis_title=y_title)
    return _style(fig, title)


def grouped_bar(df, x, columns, title, x_title, y_title, names=None):
    """One bar group per x value, one bar per column."""
    fig = go.Figure()
    for i, col in enumerate(columns):
        name = names[i] if names else col
        fig.add_bar(x=df[x], y=df[col], name=name,
                    marker_color=CONCEPT_COLOURS.get(name,
                                                     SERIES[i % len(SERIES)]),
                    hovertemplate=f"{name}: " + "%{y:.4g}<extra></extra>")
    fig.update_layout(barmode="group", xaxis_title=x_title,
                      yaxis_title=y_title)
    return _style(fig, title)
