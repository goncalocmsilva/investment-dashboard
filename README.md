# Investment Dashboard

A personal dashboard I built to track my own dividend-focused investment portfolio, with an AI advisor that answers questions about the portfolio using my written investment rules.

It started as a Streamlit app in Python and later got a React frontend served by a FastAPI backend. The interface is in Portuguese.

> The data in `examples/` is fictional. My real portfolio files are not in this repository.

## What it does

- **Portfolio view:** positions, value, cost and returns, with live prices from the Yahoo Finance API (`yfinance`), including currency conversion for tickers quoted in EUR or GBp.
- **Dividends:** dividend history, net of withholding tax, and a 12-month calendar projected from past payments.
- **Benchmark:** compares the portfolio with what the same deposits would be worth if they had gone into an index ETF.
- **AI advisor:** a chat and a structured portfolio review powered by Google Gemini. Every prompt includes the portfolio and a written investment philosophy, so the answers are checked against my own rules.
- **Rule-based checks:** deterministic warnings (concentration, idle cash, contribution streak) that do not depend on the AI.
- **Daily briefing:** a market summary for the companies I hold or watch, with a validator that rejects items about tickers outside the portfolio or watchlist.
- **Pre-purchase checklist:** a 48-hour cooldown before buying something that was not planned, with decisions stored in SQLite.
- **Dividend screener:** scores candidate companies and exports the result to Excel.
- **Broker import:** converts an XTB account statement into the transactions file.

## Stack

- **Backend:** Python, FastAPI, SQLite, yfinance, Google Gemini API
- **Frontend:** React 19, Vite, Tailwind CSS (and an earlier Streamlit version with Plotly)
- **Other:** pywebview (desktop window), Telegram Bot API (optional alerts)

## Project structure

```
app.py, pages/        Streamlit version (multi-page)
api/main.py           FastAPI backend for the React frontend
web/src/              React frontend (pages and components)
prices.py, market.py  prices, FX and market data
dividends.py          dividend history and projection
benchmark.py          comparison with an index ETF
insights.py           rule-based checks
analyzer.py, prompts.py, memory.py   AI advisor, prompts and SQLite memory
briefing_diario.py    daily briefing and its validator
examples/             fictional data to run the app
```

## Running it locally

Requirements: Python 3.11+, Node.js 20+ and a free Gemini API key (https://aistudio.google.com/apikey).

```bash
# 1. Python environment
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip ...

# 2. Example data and API key
cp examples/*.json examples/philosophy.md .
cp .env.example .env                              # then add your GEMINI_API_KEY

# 3a. Streamlit version
.venv/bin/streamlit run app.py

# 3b. React version (two terminals)
.venv/bin/python -m uvicorn api.main:app --reload --port 8000
cd web && npm install && npm run dev
```

The FastAPI docs are at http://localhost:8000/docs.

## Disclaimer

This is a learning project, not financial advice.
