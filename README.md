# DataMind: Autonomous Data Analyst

Ask a PostgreSQL database questions in plain English. DataMind finds the tables that matter, writes the SQL with a local LLM (Llama 3 on Ollama), runs it as a read-only user and explains the result. You can also upload a CSV file and get a profile, charts and a short written report.

Everything runs on your own machine. No data leaves it, and no paid API keys are needed.

![Asking the database a question](screenshots/ask-database.png)

## Project status (December 2026)

- **Works end to end locally:** asking the database, CSV analysis, the schema browser, saved history, and light and dark themes. Last tested on 10 Dec 2026 against a local PostgreSQL 18 e-commerce database with 5 tables.
- **Safety:** the database access has been hardened in four layers (see [Safety](#safety)).
- **Not done yet:** charts for database answers, follow-up questions that remember earlier answers, automated tests, authentication and deployment.
- **Known bugs:** 8 are open. They are listed under [Known issues](#known-issues).

## Features

### Ask the database
- Turns a plain-English question into a single PostgreSQL `SELECT`.
- **Schema retrieval:** a short description of each table is stored in ChromaDB. Only the 3 tables closest to the question are given to the model, which keeps the prompt small.
- **One automatic repair:** if the SQL fails, the error goes back to the model for one corrected attempt. Blocked queries are never retried.
- Explains the result in plain English.
- The result table can be sorted, copied or downloaded as CSV. The generated SQL is shown with syntax highlighting.

### Analyse a CSV file
Upload a CSV and a 5-step LangGraph workflow runs:

dataset info → missing values → statistics → charts (histogram and correlation heatmap) → written report (Llama 3)

![CSV analysis](screenshots/csv-analysis.png)

### Interface
- Next.js 16 and React 19, with conversation history saved in the browser.
- A schema browser shows every table, its columns and row counts.
- A status chip shows whether the database is connected.
- Light and dark themes follow your system setting, and the layout works on phones.

## How a question is answered

```
Question
  → 1. Intent      Llama 3 labels the question (not used further yet, see B4)
  → 2. Retrieve    ChromaDB returns the 3 most relevant table descriptions
  → 3. Generate    Llama 3 writes a SELECT using only those tables
  → 4. Check       the SQL guard rejects anything that is not one read-only SELECT
  → 5. Run         PostgreSQL runs it in a read-only transaction
  → 6. Repair      if it failed, Llama 3 gets the error and tries once more
  → 7. Explain     Llama 3 summarises the result in plain English
```

## Safety

The model writes the SQL, so the app never trusts it. There are four separate layers:

| Layer | What it does |
|---|---|
| 1. Read-only database user | The app connects as `analyst_readonly`, which only has `SELECT` rights. Even a query that got past the other layers could not change data. |
| 2. SQL guard ([sql_safety.py](backend/services/sql_safety.py)) | Allows only one statement, which must start with `SELECT` or `WITH`, and blocks write keywords such as `DELETE`, `DROP` and `UPDATE` anywhere in it. |
| 3. Read-only transaction and timeout | Each query runs inside `READ ONLY` with `statement_timeout` (10 s by default). |
| 4. Row cap | A server-side cursor stops at `QUERY_MAX_ROWS` (1,000 by default) and marks the result as truncated. |

In testing, the guard blocked all 6 unsafe or invalid queries, including a `DELETE` hidden inside a `WITH`, and allowed both safe ones.

## Measured performance

Measured on 10 Dec 2026 on one local machine, running Llama 3 (8B) through Ollama with the model already loaded. The tests were small: 6 retrieval questions and one run per timing.

| What | Result |
|---|---|
| A typical question, end to end | about 12 s (the explanation step takes about 8 s of that) |
| The first question after Ollama starts | about 10 s extra while the model loads |
| CSV upload of 1,000 rows | about 32 s (the report step takes about 28 s) |
| Schema retrieval | in 6 of 6 test questions, every table needed was in the top 3 |

## Tech stack

| Part | Technology |
|---|---|
| Backend | FastAPI, SQLAlchemy, psycopg2 |
| LLM | Llama 3 through Ollama (LangChain); `nomic-embed-text` for the CSV Q&A index (LlamaIndex) |
| Schema search | ChromaDB server in Docker (default all-MiniLM-L6-v2 embeddings) |
| CSV workflow | LangGraph, pandas, matplotlib, seaborn |
| Database | PostgreSQL |
| Frontend | Next.js 16, React 19, CSS Modules |

## Project structure

```
backend/
  main.py                    FastAPI app, CORS, /charts static files
  api/routes.py              all endpoints
  agents/                    LangGraph CSV workflow (5 nodes)
  services/                  SQL generation, guard, repair, explanation, schema search
  database/                  connection, query runner, schema extractor, read-only user script
frontend/
  app/page.js                state and API calls
  app/components/            sidebar, result table, SQL panel, composer and more
  app/lib/                   SQL highlighting, CSV export, formatting helpers
  DESIGN.md                  UI design rules and tokens
docker-compose.yml           backend, frontend and the ChromaDB service
```

## Getting started

### Prerequisites
- Python 3.11 or 3.12
- Node.js 20.9 or newer
- PostgreSQL, with your data loaded into the `public` schema
- Docker, for ChromaDB
- [Ollama](https://ollama.com)

### 1. Pull the models
```bash
ollama pull llama3
ollama pull nomic-embed-text   # used by CSV upload
```

### 2. Create the read-only database user
Open [backend/database/create_readonly_user.sql](backend/database/create_readonly_user.sql) and replace `CHANGE_ME` with a strong password. If your database is not called `postgres`, change that name too. Then run:
```bash
psql -U postgres -d postgres -f backend/database/create_readonly_user.sql
```

### 3. Configure the backend
Copy `backend/.env.example` to `backend/.env` and set `DB_PASSWORD` (plus `DB_NAME` and the other values if yours differ). Never commit `.env`.

### 4. Start ChromaDB
```bash
docker compose up -d chroma    # listens on localhost:8001
```

### 5. Start the backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
python -m uvicorn main:app --reload   # http://localhost:8000
```
Using `python -m uvicorn` instead of plain `uvicorn` also works on Windows machines where Smart App Control blocks `.exe` files inside the venv.

### 6. Build the schema index
Run this once, and again whenever the database tables change:
```bash
curl http://localhost:8000/build-schema-index
```
Retrieval works best when every table has a description. They are in `TABLE_DESCRIPTIONS` in [schema_extractor.py](backend/database/schema_extractor.py).

### 7. Start the frontend
```bash
cd frontend
npm install
npm run dev                    # http://localhost:3000
```
If the backend is not on `http://localhost:8000`, set `NEXT_PUBLIC_API_URL`.

### Running everything with Docker Compose
`docker compose up --build` defines the backend, the frontend and ChromaDB. PostgreSQL and Ollama stay on the host and are reached through `host.docker.internal`. At the moment the frontend image does not build (see B7), so use the local setup above with only ChromaDB in Docker.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Health check |
| GET | `/schema-overview` | Tables, columns, row counts and query limits (used by the UI) |
| GET | `/build-schema-index` | Rebuilds the ChromaDB index from the live database schema |
| POST | `/ask-database` | `{"question": "..."}` returns the tables used, the SQL, the result and an explanation |
| POST | `/upload-dataset` | CSV upload (multipart) returns the profile, chart paths and report |
| POST | `/chat-with-data` | Questions about the last uploaded CSV (not in the UI yet) |
| POST | `/identify-tables` | Debug: shows which tables retrieval picks for a question |
| POST | `/generate-sql` | Debug: SQL only (currently broken, see B5) |
| GET | `/test-db` | Debug: test query (currently broken, see B6) |

## Known issues

| # | Problem | Where |
|---|---|---|
| B1 | The `order_items` description mentions a `quantity` column that does not exist, so the model sometimes writes `oi.quantity`. | `database/schema_extractor.py` |
| B2 | If the model wraps its SQL in a code fence that is not marked as `sql`, `extract_sql` keeps the closing fence. The guard then blocks a valid query as "multiple statements". | `services/sql_generator.py` |
| B3 | The explainer only sees the first 10 rows, so summaries of larger results can be wrong. In one test it said "10 states" when there were 27. | `services/result_explainer.py` |
| B4 | The intent step costs an LLM call, but its result is never used in the SQL prompt. | `services/sql_generator.py` |
| B5 | `POST /generate-sql` fails with a `TypeError` because it does not pass the `intent` argument. | `api/routes.py` |
| B6 | `GET /test-db` queries a `sales_data` table that does not exist. | `api/routes.py` |
| B7 | `frontend/Dockerfile` uses Node 18, but Next.js 16 needs Node 20.9 or newer. | `frontend/Dockerfile` |
| B8 | If the model returns no SQL, `validate_sql` turns it into `FROM <table>`, which the guard then blocks. The user gets an unhelpful error. | `services/sql_generator.py` |

Also:
- `requirements.txt` includes large packages that no code imports (`torch`, `transformers`, `sentence-transformers`), which makes installs slow.
- The app is not production-ready: there is no login, and CORS allows every origin.

## Roadmap

- Fix B1 to B8
- Charts for database answers
- Follow-up questions that remember earlier answers
- Automated tests and CI
- A larger retrieval benchmark
- Shorter, less chatty explanations
- Authentication and deployment

## Author

Ravindu Lakshan
