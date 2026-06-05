# Scale Bot

A Telegram bot that reads smart scale screenshots and saves body metrics to a database.

## Compatible scales

This bot was built and tested with the Xiaomi Scale S400.
It should work with other Xiaomi smart scales too, since they all use a similar screen layout.
Other brands may work as well, as long as the scale screen shows numbers clearly in the photo.

## What it does

You send a photo of your smart scale screen to the bot on Telegram.
The bot uses an AI model to read all the numbers from the photo and extract metrics like weight, BMI, body fat, muscle mass, and more.
After extraction, you can confirm or fix any number, then save it to a PostgreSQL database.

From the bot you can also:
- Export all your data as a CSV file
- Get a chart image for any metric over the last 7, 15, or 30 days

A Flask API runs alongside the bot to handle data queries and chart generation.
Grafana and Metabase are included via Docker for data visualization.

## Requirements

- Docker and Docker Compose
- A Telegram bot token (create one via [@BotFather](https://t.me/BotFather))
- An [Avalai](https://avalai.ir) API key (used to access the Claude AI model)
- A PostgreSQL database

## Setup

1. Clone the repository.

2. Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Open `.env` and set each variable. See the section below for what each one means.

3. Start all services:

```bash
docker compose up -d
```

The bot will start automatically and create the database table on first run.

## Environment variables

| Variable | Description |
|---|---|
| `TELEGRAM_TOKEN` | Your Telegram bot token from BotFather |
| `AVALAI_API_KEY` | Your Avalai API key |
| `DB_HOST` | PostgreSQL server IP or hostname |
| `DB_USER` | PostgreSQL username |
| `DB_PASSWORD` | PostgreSQL password |
| `DB_NAME` | Database name |
| `DB_DSN` | Full PostgreSQL connection string for the bot |
| `API_BASE_URL` | URL where the Flask API is running (default: `http://localhost:5000`) |
| `API_DB_DSN` | Full PostgreSQL connection string for the API |
| `GF_SECURITY_ADMIN_PASSWORD` | Admin password for Grafana |

## Services and ports

| Service | Port |
|---|---|
| Flask API | `5000` |
| Grafana | `4000` |
| Metabase | `3000` |

## How to use the bot

1. Open Telegram and start a chat with your bot.
2. Send `/start`.
3. Press **Send Screenshot** and send a photo of your scale screen.
4. The bot will show the extracted data.
5. Confirm or fix the date and time.
6. Fix any wrong metric if needed.
7. Press **Save to database**.

To get a report, press **Reports** from the main menu and choose CSV or a chart.

## Project structure

```
.
├── main.py          # Bot entry point
├── handlers.py      # Telegram message and button handlers
├── analyzer.py      # AI image analysis
├── db.py            # Database schema and queries
├── config.py        # Config loaded from environment
├── states.py        # Per-user conversation state
├── api/             # Flask API for data and charts
├── grafana/         # Grafana dashboard and datasource config
└── docker-compose.yml
```
