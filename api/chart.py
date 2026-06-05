import io
import logging

import matplotlib
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

matplotlib.use("Agg")

logger = logging.getLogger(__name__)

_METRIC_COLORS: dict[str, str] = {
    "weight_kg": "#4F8EF7",
    "bmi": "#4F8EF7",
    "body_age_years": "#4F8EF7",
    "fat_free_body_weight_kg": "#4F8EF7",
    "body_fat_percentage": "#FF6B35",
    "fat_mass_kg": "#FF6B35",
    "visceral_fat_rating": "#FF6B35",
    "muscle_mass_kg": "#44BBA4",
    "muscle_percentage": "#44BBA4",
    "skeletal_muscle_mass_kg": "#44BBA4",
    "body_score": "#44BBA4",
    "body_water_mass_kg": "#9B5DE5",
    "body_water_percent": "#9B5DE5",
    "protein_mass_kg": "#9B5DE5",
    "protein_percentage": "#9B5DE5",
    "waist_to_hip_ratio": "#9B5DE5",
    "heart_rate_bpm": "#E84855",
    "basal_metabolic_rate_kcal": "#E84855",
    "bone_mineral_content_kg": "#F0A500",
    "bone_mineral_percentage": "#F0A500",
}

_METRIC_LABELS: dict[str, str] = {
    "weight_kg": "Weight (kg)",
    "body_score": "Body Score",
    "bmi": "BMI",
    "body_fat_percentage": "Body Fat %",
    "body_water_mass_kg": "Body Water (kg)",
    "fat_mass_kg": "Fat Mass (kg)",
    "bone_mineral_content_kg": "Bone Mineral (kg)",
    "protein_mass_kg": "Protein Mass (kg)",
    "muscle_mass_kg": "Muscle Mass (kg)",
    "muscle_percentage": "Muscle %",
    "body_water_percent": "Body Water %",
    "protein_percentage": "Protein %",
    "bone_mineral_percentage": "Bone Mineral %",
    "skeletal_muscle_mass_kg": "Skeletal Muscle (kg)",
    "visceral_fat_rating": "Visceral Fat",
    "basal_metabolic_rate_kcal": "BMR (kcal)",
    "waist_to_hip_ratio": "Waist/Hip Ratio",
    "body_age_years": "Body Age (years)",
    "fat_free_body_weight_kg": "Fat-Free Weight (kg)",
    "heart_rate_bpm": "Heart Rate (bpm)",
}


def render_chart(dates: list, values: list[float], metric: str, days: int) -> bytes:
    color = _METRIC_COLORS.get(metric, "#4F8EF7")
    label = _METRIC_LABELS.get(metric, metric)

    min_val = min(values)
    max_val = max(values)
    latest_val = values[-1]
    trend = latest_val - values[0]
    trend_str = f"+{trend:.2f}" if trend >= 0 else f"{trend:.2f}"

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    ax.yaxis.grid(True, color="#F0F0F0", linewidth=0.8, linestyle="-")
    ax.xaxis.grid(False)
    ax.set_axisbelow(True)

    ax.plot(dates, values, color=color, linewidth=2, zorder=3, solid_capstyle="round")
    ax.scatter(dates, values, color=color, s=55, zorder=4, edgecolors="white", linewidths=1.5)
    ax.scatter([dates[-1]], [latest_val], color=color, s=100, zorder=5, edgecolors="white", linewidths=2)

    ax.annotate(
        f" {latest_val}",
        xy=(dates[-1], latest_val),
        xytext=(6, 0),
        textcoords="offset points",
        ha="left",
        va="center",
        fontsize=10,
        fontweight="bold",
        color=color,
    )

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    fig.autofmt_xdate(rotation=30, ha="right")

    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#E0E0E0")
    ax.tick_params(colors="#888888", labelsize=9)

    period_label = {7: "Last 7 days", 15: "Last 15 days", 30: "Last 30 days"}.get(days, f"Last {days} days")
    ax.set_title(f"{label}  —  {period_label}", fontsize=13, fontweight="bold", color="#222222", pad=14)

    stats = f"Min: {min_val}    Max: {max_val}    Latest: {latest_val}    Trend: {trend_str}"
    fig.text(0.5, 0.93, stats, ha="center", va="center", fontsize=9, color="#888888", style="italic")

    plt.tight_layout(rect=[0, 0, 1, 0.92])

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)

    logger.info("Chart rendered — metric=%s, days=%d, points=%d", metric, days, len(values))
    return buf.getvalue()
