import logging
from datetime import datetime

import psycopg2
import psycopg2.extras

from config import DB_DSN

logger = logging.getLogger(__name__)

NUMERIC_FIELDS = [
    "weight_kg", "bmi", "body_fat_percentage", "body_water_mass_kg",
    "fat_mass_kg", "bone_mineral_content_kg", "protein_mass_kg",
    "muscle_mass_kg", "muscle_percentage", "body_water_percent",
    "protein_percentage", "bone_mineral_percentage", "skeletal_muscle_mass_kg",
    "visceral_fat_rating", "basal_metabolic_rate_kcal", "waist_to_hip_ratio",
    "body_age_years", "fat_free_body_weight_kg", "heart_rate_bpm", "body_score",
]

INTEGER_FIELDS = {
    "body_score", "visceral_fat_rating", "basal_metabolic_rate_kcal",
    "body_age_years", "heart_rate_bpm",
}


def init_db() -> None:
    logger.info("Initializing database schema")
    with psycopg2.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS scale_readings (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    recorded_at TIMESTAMP NOT NULL,
                    weight_kg NUMERIC,
                    body_score INTEGER,
                    bmi NUMERIC,
                    body_fat_percentage NUMERIC,
                    body_water_mass_kg NUMERIC,
                    fat_mass_kg NUMERIC,
                    bone_mineral_content_kg NUMERIC,
                    protein_mass_kg NUMERIC,
                    muscle_mass_kg NUMERIC,
                    muscle_percentage NUMERIC,
                    body_water_percent NUMERIC,
                    protein_percentage NUMERIC,
                    bone_mineral_percentage NUMERIC,
                    skeletal_muscle_mass_kg NUMERIC,
                    visceral_fat_rating INTEGER,
                    basal_metabolic_rate_kcal INTEGER,
                    waist_to_hip_ratio NUMERIC,
                    body_age_years INTEGER,
                    fat_free_body_weight_kg NUMERIC,
                    heart_rate_bpm INTEGER,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
        conn.commit()
    logger.info("Database schema ready")


def insert_reading(user_id: int, data: dict) -> None:
    dt_part = data.get("datetime") or {}
    date_str = dt_part.get("date") if isinstance(dt_part, dict) else None
    time_str = dt_part.get("time") if isinstance(dt_part, dict) else None

    if date_str and time_str:
        try:
            recorded_at = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        except ValueError:
            logger.warning("Could not parse datetime '%s %s', falling back to now", date_str, time_str)
            recorded_at = datetime.now()
    else:
        logger.warning("No datetime in data, using current time")
        recorded_at = datetime.now()

    logger.info("Inserting reading for user %d at %s", user_id, recorded_at)

    with psycopg2.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO scale_readings (
                    user_id, recorded_at, weight_kg, body_score, bmi,
                    body_fat_percentage, body_water_mass_kg, fat_mass_kg,
                    bone_mineral_content_kg, protein_mass_kg, muscle_mass_kg,
                    muscle_percentage, body_water_percent, protein_percentage,
                    bone_mineral_percentage, skeletal_muscle_mass_kg,
                    visceral_fat_rating, basal_metabolic_rate_kcal,
                    waist_to_hip_ratio, body_age_years, fat_free_body_weight_kg,
                    heart_rate_bpm
                ) VALUES (
                    %(user_id)s, %(recorded_at)s, %(weight_kg)s, %(body_score)s,
                    %(bmi)s, %(body_fat_percentage)s, %(body_water_mass_kg)s,
                    %(fat_mass_kg)s, %(bone_mineral_content_kg)s, %(protein_mass_kg)s,
                    %(muscle_mass_kg)s, %(muscle_percentage)s, %(body_water_percent)s,
                    %(protein_percentage)s, %(bone_mineral_percentage)s,
                    %(skeletal_muscle_mass_kg)s, %(visceral_fat_rating)s,
                    %(basal_metabolic_rate_kcal)s, %(waist_to_hip_ratio)s,
                    %(body_age_years)s, %(fat_free_body_weight_kg)s, %(heart_rate_bpm)s
                )
            """, {
                "user_id": user_id,
                "recorded_at": recorded_at,
                **{f: data.get(f) for f in NUMERIC_FIELDS},
            })
        conn.commit()

    logger.info("Reading saved successfully for user %d", user_id)
