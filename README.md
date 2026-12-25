# DataMind: Autonomous Data Analyst

Ask a PostgreSQL database questions in plain English. DataMind finds the parts of the database that matter, writes the SQL with a local LLM (Llama 3 8B on Ollama), runs it as a read-only user and explains the result. You can also upload a CSV file and get a profile, charts and a short written report.

Everything runs on your own machine. No data leaves it, and no paid API keys are needed.

**New in December 2026: a research-based pipeline.** The question-answering pipeline was rebuilt on the method from the paper *CHESS: Contextual Harnessing for Efficient SQL Synthesis* (Talaei et al., 2024), adapted to run on a laptop with an 8B model. On 40 held-back test questions over the Olist e-commerce database, it answers **31 of 40 (77.5%)** correctly. The original pipeline answers **19 of 40 (47.5%)**. See [The CHESS upgrade](#the-chess-upgrade).

![The "How CHESS answered" panel under an answer: the keywords, the stored values it found, the 7 columns it kept out of 70, and the two SQL attempts](screenshots/chess-trace.png)

## Project status (December 2026)

- **Works end to end locally:** asking the database, CSV analysis, the schema browser, saved history, and light and dark themes. Each question can use the CHESS pipeline (the default) or the original "classic" one.
- **Database:** the public Olist Brazilian e-commerce dataset in PostgreSQL 18. It has 11 tables, 70 columns and about 1.56 million rows, and a script loads it.
- **Evaluation:** 80 questions, each with a checked correct SQL query. They were split once into 40 development questions and 40 test questions, and every measured run is saved in [backend/eval/results/](backend/eval/results/).
- **Tests:** 81 automated tests (pytest).
- **Not done yet:** charts for database answers, follow-up questions that remember earlier answers, CI, authentication and deployment.
- **Known bugs:** 5 are open. They are listed under [Known issues](#known-issues).

## The CHESS upgrade

### The problem

The original pipeline gave Llama 3 the 3 tables whose descriptions best matched the question. On the Olist data this failed in three ways:

- **Missing tables.** For 9 of the 40 development questions, at least one needed table was not in the top 3. Those questions could not be answered.
- **Guessed values.** The model guessed how values are stored. For example, it wrote `payment_type = 'credit card'`, but the data says `'credit_card'`. On the test split it got 0 of 7 such questions right.
- **More tables did not fix it.** Giving the model all 11 tables scored 21/40 on test, against 19 for the top 3 (a difference within noise), and 19/40 on development, against 23. A small model gets lost in a long schema.

### The paper

CHESS ([arXiv:2405.16755](https://arxiv.org/abs/2405.16755)) splits text-to-SQL into specialised parts:

- an **information retriever**, which pulls out keywords, finds the stored values the question mentions and finds column descriptions;
- a **schema selector**, which cuts the schema down to the few columns the question needs;
- a **candidate generator**, which writes the SQL and revises it after seeing what the database returned.

The paper targets large real-world schemas and large hosted models. This project builds the paper's three-part version, CHESS (IR, SS, CG), and adapts it to a local 8B model.

### How a question is answered (CHESS)

```
Question
  → 1. Keywords       qwen2.5:3b (on the CPU) lists the key phrases, as JSON
  → 2. Stored values  a MinHash LSH index of 17,570 text values finds values the question names,
                      then checks them by spelling and by meaning (MiniLM)
  → 3. Shortlist      each keyword searches the column descriptions in ChromaDB;
                      the columns from step 2 and the join keys between tables are added
  → 4. Select         one Llama 3 call picks the tables and columns it needs,
                      and a rule adds back any join keys it left out
  → 5. Write          Llama 3 writes the SQL from the selected columns only (JSON: reasoning + SQL)
  → 6. Check and run  the SQL guard, then PostgreSQL in a read-only transaction
  → 7. Revise         on an error or an empty result, Llama 3 sees the problem and tries again (up to 3 times)
  → 8. Explain        Llama 3 summarises the result in plain English
```

Every answer in the UI shows these steps in a "How CHESS answered" panel, with the time each one took.

### Results on the test split

The 40 test questions were run once, at the end, after all tuning had been done on the development questions. The score is execution accuracy, as in the BIRD benchmark: the app's SQL and the correct SQL are both run, and their rows must match.

| Pipeline | Correct | Accuracy |
|---|---|---|
| Classic, top 3 tables (the original app, with bugs B1, B2 and B8 fixed) | 19/40 | 47.5% |
| Classic, all 11 tables | 21/40 | 52.5% |
| **CHESS** | **31/40** | **77.5%** |

- **Against the original:** CHESS got 16 questions right that the original got wrong, and 4 wrong that it got right. An exact sign test gives p = 0.012, so the gain is unlikely to be luck.
- **Against all tables:** 12 gained, 2 lost (p = 0.013).
- **No sign of overfitting:** CHESS scored 29/40 on the development questions it was tuned on, and 31/40 on the unseen test questions.
- **Cost:** CHESS takes about 17 s per question against 6 s for the original (development run, without the explanation step). It makes 3.25 LLM calls per question; the original makes 2.17.

By question type (test split):

| Type | Questions | Classic, top 3 | Classic, all tables | CHESS |
|---|---|---|---|---|
| One table | 6 | 6 | 6 | 5 |
| Two-table join | 6 | 3 | 3 | 6 |
| Join of 3 to 5 tables | 7 | 3 | 4 | 7 |
| Dates | 5 | 2 | 1 | 2 |
| Ranking | 4 | 2 | 4 | 4 |
| Stored values | 7 | 0 | 1 | 5 |
| Tricky | 5 | 3 | 2 | 2 |

These numbers come from 80 questions written for this database. They cannot be compared with scores on the BIRD benchmark.

### Which parts matter (ablation, development split)

Each row switches off one part and reruns the 40 development questions. The full pipeline scores 29/40. Two identical full runs disagreed on 2 questions, so a change of fewer than 3 questions is noise. The last column is the paper's own ablation (Table 4: 147 BIRD questions, full score 64.62%).

| Switched off | Correct | Change | Paper's change |
|---|---|---|---|
| Column descriptions | 21/40 | **−8** | without entity and context retrieval: −4.76 |
| The Llama 3 selection call (the writer gets the whole shortlist) | 25/40 | **−4** | without table / column selection: −6.12 / −5.44 |
| Shortlist and selection (the writer gets all 70 columns) | 25/40 | **−4** | — |
| Revisions (the first attempt is kept) | 27/40 | −2 (noise) | without revision: −6.80 |
| Revisions after the first | 29/40 | 0 | with one revision: −3.40 |
| Keyword shortlist (the selector sees all 70 columns) | 28/40 | −1 (noise) | without column filtering: −2.72 |
| Stored-value hints | 30/40 | +1 (noise) | part of entity and context retrieval |

What this showed:

- **Column descriptions matter most.** Without them, the model cannot tell what each column means.
- **Schema selection helped even on this small schema.** The paper warns that selection can hurt small schemas when the model is strong (Section 3.3). With an 8B model it was worth 4 questions at 70 columns.
- **Smaller prompts.** The SQL writer reads 973 characters of schema instead of 10,489, which is 10.8 times smaller. The paper reports about 5 times fewer tokens.
- **The configuration was frozen before the test run.** No switched-off part beat the full pipeline by 3 or more questions. A 3-candidate vote was also measured (28/40, twice as slow) and left out.

### A larger schema (scale test, development split)

The paper's main case is very large schemas: it merged BIRD databases into schemas of up to 4,337 columns. This is a small version of that test. A second database, `olist_scale`, holds the Olist tables plus 26 unrelated decoy tables from two public sample databases (Chinook, an online music store, and Sakila, a DVD rental shop). That makes 37 tables and 218 columns. No question needs a decoy table.

| Pipeline | Olist (70 columns) | With decoys (218 columns) | What changed |
|---|---|---|---|
| Classic, top 3 | 23/40 | 22/40 | the top 3 still cover only 31 of 40 questions |
| Classic, all tables | 19/40 | 16/40 | the prompt grew from 5,926 to 17,902 characters; made-up columns went from 2 to 5 |
| CHESS | 29/40 | 29/40 | the selector kept 0.03 decoy tables per question; median time went from 15.4 s to 17.4 s |

### What differs from the paper

| The paper | This project | Why |
|---|---|---|
| Large hosted LLMs | Llama 3 8B on a 6 GB laptop GPU; keywords by qwen2.5:3b on the CPU | free and local; keeping the keyword model off the GPU leaves Llama 3 loaded |
| Column filtering: one LLM call per column | a vector search per keyword over the column descriptions, plus join paths | one call per column would mean 70 or more calls per question |
| Table selection and column selection: two LLM calls | one LLM call, plus a rule that adds missing join keys | fewer calls on a slow local model |
| Column descriptions from BIRD's description files | a description written for each Olist column, stored as `COMMENT ON COLUMN` in PostgreSQL | Olist has no description files |
| OpenAI embeddings for matching values | MiniLM, run locally | local |
| Revision of the SQL | up to 3 revisions on an error or an empty result; after an unknown-column error, the revision sees the wider shortlist | the wider shortlist was this project's addition; on the 5 questions where it was used, switching it off changed nothing |
| The full system adds several candidates and a unit tester | one candidate | a 3-candidate vote was measured and did not help |
| BIRD: 1,534 development questions and a hidden test set | 80 questions with checked SQL, 40 for development and 40 for test | small, so changes under 3 questions are noise |

### Reproducing the numbers

Run these from `backend`, after the setup below. Each run writes [backend/eval/results/](backend/eval/results/)`<name>.json`, which is committed, and a readable report in `backend/eval/reports/<name>.md`.

```bash
python -m eval.run_eval --pipeline chess --name my_chess          # 40 development questions
python -m eval.run_eval --pipeline classic --name my_classic      # original pipeline, top 3 tables
python -m eval.run_eval --pipeline classic_all --name my_all      # original pipeline, all tables
python -m eval.run_eval --pipeline chess --ablate no_descriptions --name my_ablation
python -m eval.run_eval --pipeline gold --name my_gold            # self-test: must score 40/40
```

- **Ablations:** the `--ablate` choices are `no_descriptions`, `no_selection`, `no_schema_selection`, `no_filter`, `no_values` and `no_wide`.
- **Scale test:** put the [Chinook](https://github.com/lerocha/chinook-database) SQLite file in `<folder>/decoys/chinook/Chinook_Sqlite.sqlite` and a Sakila SQLite file in `<folder>/decoys/sakila/sakila_master.db`. Build the decoy database with `python -m database.load_scale --data <folder>`, then set `DB_NAME=olist_scale`, open `/build-schema-index` once, and add `--num-ctx 8192` to the runs: the longer prompts do not fit in Ollama's default context.
- **Test split:** it needs `--split test --final`, and is meant to be run only once.

## Features

### Ask the database
- Turns a plain-English question into a single PostgreSQL `SELECT`, with a choice of two pipelines:
  - **CHESS** (the default), described above.
  - **Classic** (the original): a short description of each table is stored in ChromaDB, Llama 3 gets the 3 tables closest to the question, and a failed query gets one repair attempt.
- A **CHESS | Classic** switch under the question box picks the pipeline for each question. `PIPELINE` in `backend/.env` sets the default.
- Blocked queries are never retried.
- Explains the result in plain English.
- The result table can be sorted, copied or downloaded as CSV. The generated SQL is shown with syntax highlighting.

How the classic pipeline answers a question:

```
Question
  → 1. Intent      Llama 3 labels the question (not used further, see B4)
  → 2. Retrieve    ChromaDB returns the 3 most relevant table descriptions
  → 3. Generate    Llama 3 writes a SELECT using only those tables
  → 4. Check       the SQL guard rejects anything that is not one read-only SELECT
  → 5. Run         PostgreSQL runs it in a read-only transaction
  → 6. Repair      if it failed, Llama 3 gets the error and tries once more
  → 7. Explain     Llama 3 summarises the result in plain English
```

### Analyse a CSV file
Upload a CSV and a 5-step LangGraph workflow runs:

dataset info → missing values → statistics → charts (histogram and correlation heatmap) → written report (Llama 3)

![CSV analysis](screenshots/csv-analysis.png)

### Interface
- Next.js 16 and React 19, with conversation history saved in the browser.
- A schema browser shows every table, its columns and row counts.
- A status chip shows whether the database is connected.
- Light and dark themes follow your system setting, and the layout works on phones.

## Safety

The model writes the SQL, so the app never trusts it. Both pipelines go through the same four layers:

| Layer | What it does |
|---|---|
| 1. Read-only database user | The app connects as `analyst_readonly`, which only has `SELECT` rights. Even a query that got past the other layers could not change data. |
| 2. SQL guard ([sql_safety.py](backend/services/sql_safety.py)) | Allows only one statement, which must start with `SELECT` or `WITH`, and blocks write keywords such as `DELETE`, `DROP` and `UPDATE` anywhere in it. |
| 3. Read-only transaction and timeout | Each query runs inside `READ ONLY` with `statement_timeout` (10 s by default). |
| 4. Row cap | A server-side cursor stops at `QUERY_MAX_ROWS` (1,000 by default) and marks the result as truncated. |

In testing, the guard blocked all 6 unsafe or invalid queries, including a `DELETE` hidden inside a `WITH`, and allowed both safe ones.

## Tech stack

| Part | Technology |
|---|---|
| Backend | FastAPI, SQLAlchemy, psycopg2 |
| LLMs (all on Ollama, through LangChain) | Llama 3 8B for selection, SQL and explanations; qwen2.5:3b for CHESS keywords; `nomic-embed-text` for the CSV Q&A index (LlamaIndex) |
| Retrieval | ChromaDB server in Docker (all-MiniLM-L6-v2 embeddings) for table and column descriptions; datasketch MinHash LSH for stored values |
| Evaluation | an execution-accuracy scorer, sqlglot (to read which tables a query uses), pytest |
| CSV workflow | LangGraph, pandas, matplotlib, seaborn |
| Database | PostgreSQL 18 |
| Frontend | Next.js 16, React 19, CSS Modules |

## Project structure

```
backend/
  main.py                       FastAPI app, CORS, /charts static files
  api/routes.py                 all endpoints
  services/pipelines.py         picks the pipeline for each question, builds the UI trace
  services/chess/               CHESS: keywords, value index and matching, column index,
                                schema graph and selection, SQL writer, candidate vote
  services/classic_pipeline.py  the original pipeline
  services/                     SQL guard, explainer, schema search, CSV helpers
  agents/                       LangGraph CSV workflow (5 nodes)
  database/                     connection, query runner, schema extractor, read-only user script,
                                Olist loader (olist/schema.sql), scale-test loader (scale/)
  eval/                         80 questions, dev/test split, scorer, run_eval, ablation and scale tables
  eval/results/                 every measured run as JSON
  tests/                        pytest suite
frontend/
  app/page.js                   state and API calls
  app/components/               sidebar, result table, SQL panel, CHESS trace panel, composer and more
  app/lib/                      SQL highlighting, CSV export, formatting helpers
  DESIGN.md                     UI design rules and tokens
docker-compose.yml              backend, frontend and the ChromaDB service
```

## Getting started

### Prerequisites
- Python 3.11 or 3.12
- Node.js 20.9 or newer
- PostgreSQL (tested with 18)
- Docker, for ChromaDB
- [Ollama](https://ollama.com)
- The Olist data from Kaggle: the [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and the [Marketing Funnel dataset](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist)

### 1. Pull the models
```bash
ollama pull llama3
ollama pull qwen2.5:3b         # CHESS keywords
ollama pull nomic-embed-text   # used by CSV upload
```

### 2. Install the backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

### 3. Create the read-only database user
Open [backend/database/create_readonly_user.sql](backend/database/create_readonly_user.sql) and replace `CHANGE_ME` with a strong password. Then run:
```bash
psql -U postgres -d postgres -f backend/database/create_readonly_user.sql
```

### 4. Load the Olist data
Unzip the e-commerce CSV files into `<folder>/ecommerce/` and the marketing funnel files into `<folder>/funnel/`. Then, from `backend`:
```bash
python -m database.load_olist --data <folder>
```
It asks for the `postgres` admin password, which is not saved anywhere. It then creates the `olist` database and loads the 11 tables with their keys and descriptions. Finally it lets `analyst_readonly` read them. If anything fails, nothing is kept.

### 5. Configure the backend
Copy `backend/.env.example` to `backend/.env` and set `DB_PASSWORD` to the read-only user's password. `DB_NAME=olist` is already set. To make the original pipeline the default, add `PIPELINE=classic`. Never commit `.env`.

### 6. Start ChromaDB and the backend
```bash
docker compose up -d chroma            # listens on localhost:8001
cd backend
python -m uvicorn main:app --reload    # http://localhost:8000
```
Using `python -m uvicorn` instead of plain `uvicorn` also works on Windows machines where Smart App Control blocks `.exe` files inside the venv.

### 7. Build the indexes
Run this once, and again whenever the database tables change:
```bash
curl http://localhost:8000/build-schema-index
```
It builds three indexes: the table descriptions (classic), the column descriptions (CHESS) and the stored values (CHESS). The descriptions come from the `COMMENT ON` text in the database, and from `TABLE_DESCRIPTIONS` in [schema_extractor.py](backend/database/schema_extractor.py).

### 8. Start the frontend
```bash
cd frontend
npm install
npm run dev                    # http://localhost:3000
```
If the backend is not on `http://localhost:8000`, set `NEXT_PUBLIC_API_URL`.

### Running everything with Docker Compose
`docker compose up --build` defines the backend, the frontend and ChromaDB. PostgreSQL and Ollama stay on the host and are reached through `host.docker.internal`. At the moment the frontend image does not build (see B7), so use the local setup above with only ChromaDB in Docker.

### Running the tests
```bash
cd backend
python -m pytest
```

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Health check |
| GET | `/schema-overview` | Tables, columns, row counts, query limits and the default pipeline (used by the UI) |
| GET | `/build-schema-index` | Rebuilds the three indexes from the live database |
| POST | `/ask-database` | `{"question": "...", "pipeline": "chess"}`. `pipeline` is optional (`chess` or `classic`). Returns the pipeline, the tables used, the SQL, the result, an explanation and, for CHESS, a trace of each step. |
| POST | `/upload-dataset` | CSV upload (multipart) returns the profile, chart paths and report |
| POST | `/chat-with-data` | Questions about the last uploaded CSV (not in the UI yet) |
| POST | `/identify-tables` | Debug: shows which tables the classic retrieval picks for a question |
| POST | `/generate-sql` | Debug: SQL only (currently broken, see B5) |
| GET | `/test-db` | Debug: test query (currently broken, see B6) |

## Known issues

| # | Problem | Where |
|---|---|---|
| B3 | The explainer only sees the first 10 rows, so summaries of larger results can be wrong. In one test it said "10 states" when there were 27. | `services/result_explainer.py` |
| B4 | The classic pipeline's intent step costs an LLM call, but its result is never used in the SQL prompt. CHESS replaced it with the keyword step. | `services/sql_generator.py` |
| B5 | `POST /generate-sql` fails with a `TypeError` because it does not pass the `intent` argument. | `api/routes.py` |
| B6 | `GET /test-db` queries a `sales_data` table that does not exist. | `api/routes.py` |
| B7 | `frontend/Dockerfile` uses Node 18, but Next.js 16 needs Node 20.9 or newer. | `frontend/Dockerfile` |

B1, B2 and B8 were fixed in December 2026.

Also:
- **The `REPLACE` keyword:** the SQL guard blocks the word `REPLACE` anywhere, so queries that need PostgreSQL's `REPLACE()` string function are blocked.
- **CHESS mistakes (test split):** it still gets 3 of 5 date questions and 3 of 5 tricky questions wrong. In one simple question it added a filter nobody asked for.
- **Unused packages:** `requirements.txt` includes large packages that no code imports (`torch`, `transformers`, `sentence-transformers`), which makes installs slow.
- **Not production-ready:** there is no login, and CORS allows every origin.

## Roadmap

- Fix B3 to B7
- Better date handling in CHESS, its weakest question type
- A faster CHESS pipeline
- Charts for database answers
- Follow-up questions that remember earlier answers
- CI for the test suite
- Authentication and deployment

## Credits and licences

- **Method:** S. Talaei, M. Pourreza, Y.-C. Chang, A. Mirhoseini and A. Saberi, *CHESS: Contextual Harnessing for Efficient SQL Synthesis*, arXiv:2405.16755, 2024. This project re-implements the paper's ideas independently. It does not use the authors' code.
- **Data:** the Olist [Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and [Marketing Funnel](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist) datasets, licensed CC BY-NC-SA 4.0. The data is not in this repository.
- **Scale-test decoys:** the Chinook (MIT licence) and Sakila (BSD licence) sample databases. Only the table definitions are in this repository. The rows are read from their SQLite files at load time.

## Author

Ravindu Lakshan
