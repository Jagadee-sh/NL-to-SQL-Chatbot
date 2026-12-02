# NL-to-SQL Chatbot

**Transform plain English into SQL — instantly, offline, no API key required.**

> 🎯 **The Problem:** Non-technical users can't write SQL; analysts are bottlenecks.
> **💡 Solution:** A rule-based NL-to-SQL engine with a free local-model fallback, running 100% offline.

---

## 📦 Installation

```bash
# 1. Clone the repo
git clone https://github.com/Jagadee-sh/NL-to-SQL-Chatbot.git
cd nl2sql-chatbot

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Initialize the database (synthetic demo by default)
python data/seed.py

# 5. (Optional) Download Chinook public database
python data/download_chinook.py

# 6. Run the app
streamlit run app.py
```

---

## 🚀 Usage

### Launch the app
```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`.

### Data Sources
Select from the sidebar:
- **Synthetic demo** — default, contains customers + orders + products (50/30/500/1500 rows).
- **Chinook public** — popular sample DB (tables: artists, albums, tracks, invoices, customers).
- **Upload CSV** — upload any CSV; columns are sanitized and registered as a temporary SQL table.

### Enter a Question
Use the chat input at the bottom: `"Ask a question in plain English…"`

### Supported Patterns
| Question | Expected SQL Pattern |
|---|---|
| `top 5 customers by revenue` | `SELECT ... ORDER BY total DESC LIMIT 5` |
| `revenue by city` | `SELECT city, SUM(amount) ... GROUP BY city` |
| `orders last month` | `SELECT ... WHERE order_date >= DATE_SUB(CURRENT_DATE, INTERVAL 1 MONTH)` |
| `how many customers` | `SELECT COUNT(*) FROM customers` |
| `average order amount` | `SELECT AVG(amount) AS avg_order FROM orders` |
| `orders between 100 and 500` | `SELECT ... WHERE amount BETWEEN 100 AND 500` |
| `products containing 'phone'` | `SELECT ... WHERE name LIKE '%phone%'` |
| `cities with more than 10 customers` | `SELECT city ... HAVING COUNT(*) > 10` |

### Features
- **⚡ Rule-based pipeline** — instant, deterministic, zero cost.
- **🤖 Local model fallback** — google/flan-t5-base if rules miss your phrasing.
- **🔐 No API keys** — runs entirely on your machine (CPU supported).
- **📊 Auto-charting** — bar charts for string + numeric, line charts for datetime + numeric.
- **📜 Query history** — view, clear, and track methods used.
- **📈 Evaluation** — run against 20+ gold Q→SQL pairs.
- **🛡️ SQL validator** — blocks DROP, DELETE, INSERT, UPDATE, comments, multi-statements.
- **💡 SQL explainer** — reads SQL and produces plain English explanation.
- **💾 CSV download** — one-click download of query results.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    A[User Question] --> B{Rule-based Parser}
    B -->|Success| C[Template Matcher → SQL]
    C --> D[Validator ✅]
    D -->|Pass| E[Executor → Results]
    D -->|Fail| F{Use Local Model?}
    F -->|Yes| G[Local Model (flan-t5/base)]
    G -->|SQL| H[Validator ✅]
    H -->|Pass| E
    F -->|No| I[Error Response]
    C -->|Fail| F
    style A fill:#e3f2fd,stroke:#1976d2
    style C fill:#c8e6c9,stroke:#388e3c
    style F fill:#fff9c4,stroke:#f57f17
```

---

## 📊 Evaluation

Run evaluation against the gold set (20+ Q→SQL pairs):

```bash
python scripts/evaluate.py
```

Outputs:
- **Accuracy %** — rule-based hit rate
- **Average latency** — ms per query
- **Per-query table** — generated SQL, method, match/mismatch

Results saved to `evaluation_report.json`.

---

## 🌐 Deployment on Streamlit Cloud

1. Push this repo to GitHub.
2. On Streamlit Cloud, **New App** → select repo → set **Main file**: `app.py`.
3. In **Advanced settings**, add `.env` variables from `.env.example` (or leave defaults).
4. Deploy — the app will auto-download dependencies and start.

---

## 🐳 Docker

```bash
docker build -t nl2sql .
docker run -p 8501:8501 nl2sql
```

App will be available at `http://localhost:8501`.

---

## 📄 License

MIT. See `LICENSE` for details.

---

## 📁 Folder Structure

```text
nl2sql-chatbot/
├── app.py                      # Streamlit UI (entry point)
├── .env.example                # Environment variables template
├── .gitignore                  # Git ignore rules
├── requirements.txt            # Pinned Python dependencies
├── pytest.ini                  # pytest config
├── pyproject.toml              # Project metadata & black/ruff config
├── Dockerfile                  # Docker deployment
├── README.md                   # This file
├── LICENSE                     # MIT license
├── .streamlit/
│   └── config.toml             # Streamlit theme & server config
├── data/
│   ├── seed.py                 # Create synthetic company.db
│   ├── download_chinook.py     # Download Chinook public DB
│   ├── gold_set.json           # 20+ Q→SQL pairs for eval
│   └── .gitkeep
├── src/
│   ├── __init__.py
│   ├── config.py               # Settings loaded from .env
│   ├── utils.py                # Helpers: clean_sql, format_results, safe_import
│   ├── database.py             # SQLAlchemy 2.x DatabaseManager
│   ├── schema_extractor.py     # Extract schema string from engine
│   ├── intent_parser.py        # Rule-based NL→Intent (core)
│   ├── template_matcher.py     # Rule-based Intent→SQL builder
│   ├── local_model.py          # Fallback: flan-t5 / sqlcoder (lazy-loaded)
│   ├── nl2sql.py               # Orchestrator (rules → fallback)
│   ├── validator.py            # SQL security & syntax validation
│   ├── executor.py             # Safe query execution + logging
│   ├── visualizer.py           # Auto-charting in Streamlit
│   ├── explainer.py            # SQL→English (rule-based)
│   ├── history.py              # Session-state query history
│   └── uploader.py             # CSV upload → temp SQLite table
├── scripts/
│   └── evaluate.py             # Run evaluation against gold_set.json
├── tests/
│   ├── __init__.py
│   ├── test_intent_parser.py   # 10+ cases
│   ├── test_template_matcher.py# Template SQL output verification
│   ├── test_validator.py       # 12+ validation cases
│   ├── test_executor.py        # In-memory SQLite tests
│   └── test_nl2sql.py          # Orchestrator integration tests
├── data/company.db             # Synthetic database (created by seed.py)
├── data/chinook.db             # Chinook database (created by download_chinook.py)
└── logs/
    └── .gitkeep                # Query log (queries.log)
```

---

## 🛡️ Non-negotiables

- ✅ No paid APIs — rule-based + transformers local model only.
- ✅ Every import exists in `requirements.txt`.
- ✅ All files are syntactically valid Python/JSON/Markdown.
- ✅ Tests are designed to pass (80%+ coverage on core modules).
- ✅ `app.py` runs with `streamlit run app.py` after `pip install -r requirements.txt` and `python data/seed.py`.
- ✅ Rule-based pipeline handles the 20 gold queries correctly (defines accuracy).
- ✅ Local model lazy-loads (app starts in <3s even without the model).
# NL-to-SQL-Chatbot
