import json
import logging
from datetime import datetime

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from analyzer import analyze_image
from config import API_BASE_URL
from db import INTEGER_FIELDS, NUMERIC_FIELDS, insert_reading
from states import State, get_user_state, reset_user_state

logger = logging.getLogger(__name__)

_FIELD_LABELS: dict[str, str] = {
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

_CB_MM_SCREENSHOT = "mm:screenshot"
_CB_MM_REPORTS = "mm:reports"
_CB_MM_BACK = "mm:back"
_CB_DT_OK = "dt:ok"
_CB_DT_MANUAL = "dt:manual"
_CB_DT_NOW = "dt:now"
_CB_MC_SAVE = "mc:save"
_CB_MC_EDIT = "mc:edit"
_CB_RP_CSV = "rp:csv"
_CB_RP_IMAGE = "rp:image"
_CB_MF_PREFIX = "mf:"
_CB_RP_PERIOD_PREFIX = "rp_period:"
_CB_RM_PREFIX = "rm:"

_REPORT_PERIODS = {
    "7": "Last 7 days",
    "15": "Last 15 days",
    "30": "Last 30 days",
}


def _main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Send Screenshot", callback_data=_CB_MM_SCREENSHOT)],
        [InlineKeyboardButton("Reports", callback_data=_CB_MM_REPORTS)],
    ])


def _report_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("CSV Export", callback_data=_CB_RP_CSV)],
        [InlineKeyboardButton("Image Report (coming soon)", callback_data=_CB_RP_IMAGE)],
        [InlineKeyboardButton("Back", callback_data=_CB_MM_BACK)],
    ])


def _datetime_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Yes, correct", callback_data=_CB_DT_OK)],
        [InlineKeyboardButton("Enter manually", callback_data=_CB_DT_MANUAL)],
        [InlineKeyboardButton("Use current time", callback_data=_CB_DT_NOW)],
    ])


def _metric_choice_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Save to database", callback_data=_CB_MC_SAVE)],
        [InlineKeyboardButton("Correct a metric", callback_data=_CB_MC_EDIT)],
    ])


def _metric_field_keyboard(callback_prefix: str = _CB_MF_PREFIX) -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for field in NUMERIC_FIELDS:
        label = _FIELD_LABELS.get(field, field)
        row.append(InlineKeyboardButton(label, callback_data=f"{callback_prefix}{field}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)


def _report_period_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Last 7 days", callback_data=f"{_CB_RP_PERIOD_PREFIX}7")],
        [InlineKeyboardButton("Last 15 days", callback_data=f"{_CB_RP_PERIOD_PREFIX}15")],
        [InlineKeyboardButton("Last 30 days", callback_data=f"{_CB_RP_PERIOD_PREFIX}30")],
        [InlineKeyboardButton("Back", callback_data=_CB_MM_BACK)],
    ])


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    logger.info("User %d sent /start", user_id)
    reset_user_state(user_id)
    await update.message.reply_text(
        "Welcome to Scale Bot! What would you like to do?",
        reply_markup=_main_menu_keyboard(),
    )


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    logger.info("User %d sent a photo", user_id)
    await update.message.reply_text("Processing image...")
    photo = update.message.photo[-1]
    file = await context.bot.get_file(photo.file_id)
    image_bytes = await file.download_as_bytearray()
    await _process_image(bytes(image_bytes), update)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    doc = update.message.document
    if not doc.mime_type or not doc.mime_type.startswith("image/"):
        logger.info("User %d sent a non-image document (mime: %s), ignoring", user_id, doc.mime_type)
        await update.message.reply_text("Only image files are supported.")
        return
    logger.info("User %d sent an image document — mime: %s", user_id, doc.mime_type)
    await update.message.reply_text("Processing image file...")
    file = await context.bot.get_file(doc.file_id)
    image_bytes = await file.download_as_bytearray()
    await _process_image(bytes(image_bytes), update)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    text = update.message.text.strip()
    us = get_user_state(user_id)
    state = us["state"]

    logger.debug("User %d sent text '%s' in state %s", user_id, text, state.name)

    if state == State.WAITING_MANUAL_DATETIME:
        await _handle_manual_datetime(update, us, text)

    elif state == State.WAITING_METRIC_VALUE:
        await _handle_metric_value(update, us, text)

    elif state in (
        State.WAITING_DATETIME_CHOICE,
        State.WAITING_METRIC_CHOICE,
        State.WAITING_METRIC_NAME,
        State.WAITING_REPORT_PERIOD,
        State.WAITING_REPORT_METRIC,
    ):
        await update.message.reply_text("Please use the buttons above to continue.")

    else:
        await update.message.reply_text(
            "What would you like to do?",
            reply_markup=_main_menu_keyboard(),
        )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data
    us = get_user_state(user_id)

    logger.debug("User %d pressed button — callback_data=%s, state=%s", user_id, data, us["state"].name)

    await query.answer()

    if data == _CB_MM_SCREENSHOT:
        logger.info("User %d selected: send screenshot", user_id)
        await query.edit_message_text("Ready! Send me a photo of your scale screen.")

    elif data == _CB_MM_REPORTS:
        logger.info("User %d opened reports menu", user_id)
        await query.edit_message_text(
            "Choose a report type:",
            reply_markup=_report_menu_keyboard(),
        )

    elif data == _CB_MM_BACK:
        await query.edit_message_text(
            "What would you like to do?",
            reply_markup=_main_menu_keyboard(),
        )

    elif data == _CB_RP_CSV:
        await _handle_csv_export(query, user_id)

    elif data == _CB_RP_IMAGE:
        logger.info("User %d opened image report — selecting period", user_id)
        us["state"] = State.WAITING_REPORT_PERIOD
        await query.edit_message_text(
            "Select the time period:",
            reply_markup=_report_period_keyboard(),
        )

    elif data.startswith(_CB_RP_PERIOD_PREFIX):
        days_str = data[len(_CB_RP_PERIOD_PREFIX):]
        if days_str not in _REPORT_PERIODS:
            logger.warning("User %d sent unknown period '%s'", user_id, days_str)
            return
        us["report_period"] = int(days_str)
        us["state"] = State.WAITING_REPORT_METRIC
        period_label = _REPORT_PERIODS[days_str]
        logger.info("User %d selected period: %s days", user_id, days_str)
        await query.edit_message_text(
            f"Period: {period_label}\n\nSelect the metric:",
            reply_markup=_metric_field_keyboard(callback_prefix=_CB_RM_PREFIX),
        )

    elif data.startswith(_CB_RM_PREFIX):
        field = data[len(_CB_RM_PREFIX):]
        if field not in NUMERIC_FIELDS:
            logger.warning("User %d selected unknown report metric '%s'", user_id, field)
            await query.answer("Unknown metric.", show_alert=True)
            return
        days = us.get("report_period", 7)
        await _handle_image_report(query, user_id, field, days)

    elif data == _CB_DT_OK:
        await _on_datetime_confirmed(query, us)

    elif data == _CB_DT_MANUAL:
        us["state"] = State.WAITING_MANUAL_DATETIME
        await query.edit_message_text(
            "Enter the datetime in this format: YYYY-MM-DD HH:MM\nExample: 2026-06-02 08:30"
        )

    elif data == _CB_DT_NOW:
        now = datetime.now()
        us["data"]["datetime"] = {
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
        }
        logger.info("User %d set datetime to current time: %s", user_id, now)
        await query.edit_message_text(f"Datetime set to current time: {now.strftime('%Y-%m-%d %H:%M')}")
        us["state"] = State.WAITING_METRIC_CHOICE
        await query.message.reply_text(
            "Does any metric need correction?",
            reply_markup=_metric_choice_keyboard(),
        )

    elif data == _CB_MC_SAVE:
        await query.edit_message_reply_markup(reply_markup=None)
        await _save_to_db(user_id, us, query.message)

    elif data == _CB_MC_EDIT:
        us["state"] = State.WAITING_METRIC_NAME
        await query.edit_message_text(
            "Select the metric you want to correct:",
            reply_markup=_metric_field_keyboard(),
        )

    elif data.startswith(_CB_MF_PREFIX):
        field = data[len(_CB_MF_PREFIX):]
        if field not in NUMERIC_FIELDS:
            logger.warning("User %d selected unknown field '%s'", user_id, field)
            await query.answer("Unknown field.", show_alert=True)
            return
        us["pending_metric"] = field
        us["state"] = State.WAITING_METRIC_VALUE
        current_val = us["data"].get(field)
        label = _FIELD_LABELS.get(field, field)
        logger.info("User %d selected metric '%s' for correction (current: %s)", user_id, field, current_val)
        await query.edit_message_text(
            f"Selected: {label}\nCurrent value: {current_val}\n\nType the correct value:"
        )

    else:
        logger.warning("User %d sent unknown callback_data: '%s'", user_id, data)


async def _process_image(image_bytes: bytes, update: Update) -> None:
    user_id = update.effective_user.id
    msg = update.message

    try:
        data = analyze_image(image_bytes)
    except Exception:
        logger.exception("Unexpected error from analyzer for user %d", user_id)
        await msg.reply_text("Unexpected error while analyzing the image. Please try again.")
        return

    if not data:
        logger.warning("Analyzer returned no data for user %d", user_id)
        await msg.reply_text(
            "Could not extract data from the image. Please send a clearer photo of the scale screen."
        )
        return

    pretty = json.dumps(data, indent=2, ensure_ascii=False)
    if len(pretty) + 10 <= 4096:
        await msg.reply_text(f"```json\n{pretty}\n```", parse_mode="Markdown")
    else:
        await msg.reply_document(document=pretty.encode("utf-8"), filename="scale_data.json")

    us = get_user_state(user_id)
    us["data"] = data
    us["state"] = State.WAITING_DATETIME_CHOICE

    dt = data.get("datetime")
    dt_str = f"{dt.get('date', '?')} {dt.get('time', '?')}" if isinstance(dt, dict) else "not found"
    await msg.reply_text(
        f"Extracted datetime: {dt_str}\n\nIs this correct?",
        reply_markup=_datetime_keyboard(),
    )


async def _on_datetime_confirmed(query, us: dict) -> None:
    dt = us["data"].get("datetime")
    dt_str = f"{dt.get('date', '?')} {dt.get('time', '?')}" if isinstance(dt, dict) else "not found"
    logger.info("Datetime confirmed: %s", dt_str)
    await query.edit_message_text(f"Datetime confirmed: {dt_str}")
    us["state"] = State.WAITING_METRIC_CHOICE
    await query.message.reply_text(
        "Does any metric need correction?",
        reply_markup=_metric_choice_keyboard(),
    )


async def _handle_manual_datetime(update: Update, us: dict, text: str) -> None:
    msg = update.message
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d %H:%M")
        us["data"]["datetime"] = {
            "date": parsed.strftime("%Y-%m-%d"),
            "time": parsed.strftime("%H:%M"),
        }
        us["state"] = State.WAITING_METRIC_CHOICE
        logger.info("User set manual datetime: %s", text)
        await msg.reply_text(f"Datetime set to: {text}")
        await msg.reply_text(
            "Does any metric need correction?",
            reply_markup=_metric_choice_keyboard(),
        )
    except ValueError:
        await msg.reply_text(
            "Invalid format. Please use YYYY-MM-DD HH:MM\nExample: 2026-06-02 08:30"
        )


async def _handle_metric_value(update: Update, us: dict, text: str) -> None:
    msg = update.message
    metric = us["pending_metric"]
    label = _FIELD_LABELS.get(metric, metric)
    try:
        value = int(text) if metric in INTEGER_FIELDS else float(text)
        us["data"][metric] = value
        us["pending_metric"] = None
        us["state"] = State.WAITING_METRIC_CHOICE
        logger.info("User corrected metric '%s' to %s", metric, value)
        await msg.reply_text(f"{label} updated to {value}.")
        await msg.reply_text(
            "Does any metric need correction?",
            reply_markup=_metric_choice_keyboard(),
        )
    except ValueError:
        await msg.reply_text("Invalid number. Please enter a valid numeric value.")


async def _handle_csv_export(query, user_id: int) -> None:
    logger.info("CSV export requested for user %d", user_id)
    await query.edit_message_text("Generating CSV report...")

    url = f"{API_BASE_URL}/api/v1/users/{user_id}/export/csv"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.error("API returned %d for user %d — %s", exc.response.status_code, user_id, exc)
        await query.message.reply_text("Failed to generate report. Please try again.")
        await query.message.reply_text(
            "What would you like to do?",
            reply_markup=_main_menu_keyboard(),
        )
        return
    except httpx.RequestError:
        logger.exception("Could not reach API for CSV export — user %d", user_id)
        await query.message.reply_text("Report service is unavailable. Please try again later.")
        await query.message.reply_text(
            "What would you like to do?",
            reply_markup=_main_menu_keyboard(),
        )
        return

    await query.message.reply_document(
        document=response.content,
        filename=f"scale_data_{user_id}.csv",
        caption="Here is your scale data export.",
    )
    logger.info("CSV sent to user %d (%d bytes)", user_id, len(response.content))

    await query.message.reply_text(
        "What would you like to do?",
        reply_markup=_main_menu_keyboard(),
    )


async def _handle_image_report(query, user_id: int, metric: str, days: int) -> None:
    label = _FIELD_LABELS.get(metric, metric)
    period_label = _REPORT_PERIODS.get(str(days), f"{days} days")
    logger.info("Image report — user_id=%d, metric=%s, days=%d", user_id, metric, days)

    await query.edit_message_text(f"Generating chart for {label} ({period_label})...")

    url = f"{API_BASE_URL}/api/v1/users/{user_id}/chart/{metric}?days={days}"
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(url)

        if response.status_code == 404:
            logger.info("No data for user_id=%d, metric=%s, days=%d", user_id, metric, days)
            await query.message.reply_text(
                f"No data found for {label} in the last {days} days."
            )
            await query.message.reply_text(
                "What would you like to do?",
                reply_markup=_main_menu_keyboard(),
            )
            return

        response.raise_for_status()

    except httpx.HTTPStatusError as exc:
        logger.error("Chart API returned %d — user_id=%d", exc.response.status_code, user_id)
        await query.message.reply_text("Failed to generate chart. Please try again.")
        await query.message.reply_text(
            "What would you like to do?",
            reply_markup=_main_menu_keyboard(),
        )
        return
    except httpx.RequestError:
        logger.exception("Could not reach API for chart — user_id=%d", user_id)
        await query.message.reply_text("Chart service is unavailable. Please try again later.")
        await query.message.reply_text(
            "What would you like to do?",
            reply_markup=_main_menu_keyboard(),
        )
        return

    await query.message.reply_photo(
        photo=response.content,
        caption=f"{label} — {period_label}",
    )
    logger.info("Chart sent to user_id=%d (%d bytes)", user_id, len(response.content))

    reset_user_state(user_id)
    await query.message.reply_text(
        "What would you like to do?",
        reply_markup=_main_menu_keyboard(),
    )


async def _save_to_db(user_id: int, us: dict, msg) -> None:
    try:
        insert_reading(user_id, us["data"])
        reset_user_state(user_id)
        logger.info("Reading saved successfully for user %d", user_id)
        await msg.reply_text("Data saved to database successfully.")
    except Exception:
        logger.exception("Failed to save reading to database for user %d", user_id)
        await msg.reply_text("Error saving to database. Please try again.")
        return

    await msg.reply_text(
        "What would you like to do?",
        reply_markup=_main_menu_keyboard(),
    )
