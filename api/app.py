import csv
import io
import logging
import os

import psycopg2
import psycopg2.extras
from flask import Flask, abort, jsonify, make_response, request
from psycopg2 import sql

from chart import render_chart

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)
app = Flask(__name__)

DB_DSN = os.environ["DB_DSN"]

_EXPORT_COLUMNS = [
    "id", "user_id", "recorded_at",
    "weight_kg", "body_score", "bmi",
    "body_fat_percentage", "body_water_mass_kg", "fat_mass_kg",
    "bone_mineral_content_kg", "protein_mass_kg", "muscle_mass_kg",
    "muscle_percentage", "body_water_percent", "protein_percentage",
    "bone_mineral_percentage", "skeletal_muscle_mass_kg",
    "visceral_fat_rating", "basal_metabolic_rate_kcal",
    "waist_to_hip_ratio", "body_age_years", "fat_free_body_weight_kg",
    "heart_rate_bpm", "created_at",
]


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/v1/users/<int:user_id>/readings")
def get_readings(user_id: int):
    logger.info("GET readings — user_id=%d", user_id)
    with psycopg2.connect(DB_DSN) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT * FROM scale_readings WHERE user_id = %s ORDER BY recorded_at ASC",
                (user_id,),
            )
            rows = [dict(row) for row in cur.fetchall()]
    logger.info("Returning %d readings for user_id=%d", len(rows), user_id)
    return jsonify(rows)


@app.route("/api/v1/users/<int:user_id>/export/csv")
def export_csv(user_id: int):
    logger.info("CSV export — user_id=%d", user_id)
    with psycopg2.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM scale_readings WHERE user_id = %s ORDER BY recorded_at ASC",
                (user_id,),
            )
            rows = cur.fetchall()
            col_names = [desc[0] for desc in cur.description]

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(col_names)
    writer.writerows(rows)

    logger.info("CSV ready — %d rows for user_id=%d", len(rows), user_id)

    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = f"attachment; filename=scale_data_{user_id}.csv"
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    return response


_VALID_METRICS = {
    "weight_kg", "body_score", "bmi", "body_fat_percentage", "body_water_mass_kg",
    "fat_mass_kg", "bone_mineral_content_kg", "protein_mass_kg", "muscle_mass_kg",
    "muscle_percentage", "body_water_percent", "protein_percentage",
    "bone_mineral_percentage", "skeletal_muscle_mass_kg", "visceral_fat_rating",
    "basal_metabolic_rate_kcal", "waist_to_hip_ratio", "body_age_years",
    "fat_free_body_weight_kg", "heart_rate_bpm",
}


@app.route("/api/v1/users/<int:user_id>/chart/<metric>")
def get_chart(user_id: int, metric: str):
    if metric not in _VALID_METRICS:
        abort(400, description=f"Unknown metric: {metric}")

    days = request.args.get("days", 7, type=int)
    if days not in (7, 15, 30):
        abort(400, description="days must be 7, 15, or 30")

    logger.info("Chart request — user_id=%d, metric=%s, days=%d", user_id, metric, days)

    with psycopg2.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("""
                    SELECT recorded_at, {col}
                    FROM scale_readings
                    WHERE user_id = %s
                      AND recorded_at >= NOW() - %s * INTERVAL '1 day'
                      AND {col} IS NOT NULL
                    ORDER BY recorded_at ASC
                """).format(col=sql.Identifier(metric)),
                (user_id, days),
            )
            rows = cur.fetchall()

    if not rows:
        logger.info("No data for user_id=%d, metric=%s, days=%d", user_id, metric, days)
        abort(404, description="No data found for the requested period")

    dates = [row[0] for row in rows]
    values = [float(row[1]) for row in rows]

    img_bytes = render_chart(dates, values, metric, days)

    response = make_response(img_bytes)
    response.headers["Content-Type"] = "image/png"
    response.headers["Content-Disposition"] = f"inline; filename=chart_{metric}_{days}d.png"
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
