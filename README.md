# Unisource Trading — Assignments

Two independent mini-projects:

| # | Folder | What it does |
|---|--------|--------------|
| 1 | `currency/` | Python script that fetches live USD exchange rates, computes day-over-day % change, and writes a dated CSV report |
| 2 | `sql/` | SQL analytics queries against the Northwind sample database (PostgreSQL primary, SQLite alternatives inline) |

---

## Project 1 — Currency Exchange Rate Report

### Prerequisites

- Python 3.9+
- A free API key from [exchangerate.host](https://exchangerate.host) (sign up → API Access)

### Setup (first time)

**Step 1 — Install dependencies**

Windows (Command Prompt or PowerShell):
```
cd currency
pip install -r requirements.txt
```

WSL / Linux / macOS:
```bash
cd currency
pip install -r requirements.txt
```

**Step 2 — Add your API key**

Windows (Command Prompt):
```
copy .env.example .env
```

WSL / Linux / macOS:
```bash
cp .env.example .env
```

Then open `.env` in any text editor and replace `your_api_key_here` with your actual key:
```
EXCHANGE_RATE_API_KEY=your_api_key_here
```

> `.env` is listed in `.gitignore` and will never be committed or shared. Each person uses their own key.

### Run

Windows (Command Prompt or PowerShell):
```
cd currency
python exchange_rate_report.py
```

WSL / Linux / macOS:
```bash
cd currency
python3 exchange_rate_report.py
```

**Console output (example)**

```
Currency            Today    Yesterday   % Change  Significant
--------------------------------------------------------------
INR             92.897150    92.963595   -0.0715%  No
AED              3.673150     3.673150    0.0000%  No
USD              1.000000     1.000000    0.0000%  No
EUR              0.867491     0.866480    0.1167%  No
GBP              0.756585     0.755650    0.1237%  No
BRL              5.139702     5.139703   -0.0000%  No
MXN             17.793950    17.770199    0.1337%  No
```

A CSV is written to `reports/exchange_rates_YYYYMMDD.csv` and details are appended to `logs/exchange_rate.log`. Both folders are created automatically on first run.

### Verify output

Windows (Command Prompt) — replace the date with today's date:
```
type reports\exchange_rates_20260407.csv
type logs\exchange_rate.log
```

Windows (PowerShell):
```powershell
Get-Content reports\exchange_rates_20260407.csv
Get-Content logs\exchange_rate.log
```

WSL / Linux / macOS:
```bash
cat reports/exchange_rates_$(date +%Y%m%d).csv
tail -20 logs/exchange_rate.log
```

### Notes

- All 7 currencies are supported including **AED** (UAE Dirham).
- A move larger than **0.5%** is flagged as `significant = Yes` in the CSV.
- The free plan allows 1,500 requests/month. The script uses 2 requests per run (today + yesterday), so daily runs use ~60 requests/month.

### Schedule automatically (optional)

**Windows Task Scheduler** — open Command Prompt as Administrator and run (replace `C:\path\to\` with the actual path to the cloned project):

```
schtasks /Create /SC DAILY /TN "ExchangeRateReport" /TR "python C:\path\to\currency\exchange_rate_report.py" /ST 08:00 /F
```

**WSL / Linux / macOS cron** — run `crontab -e` and add:

```
0 8 * * * /usr/bin/python3 /path/to/currency/exchange_rate_report.py
```

---

## Project 2 — Northwind SQL Analytics

### Prerequisites

Choose **one** of the following:

| Engine | Minimum version |
|--------|----------------|
| PostgreSQL | 11+ (required for the stored function) |
| SQLite | 3.x (use inline SQLite alternatives; skip the `CREATE FUNCTION` block) |

### Setup — PostgreSQL

1. **Get the Northwind dump**

   Windows (Command Prompt or PowerShell):
   ```
   git clone https://github.com/pthom/northwind_psql.git
   ```

   WSL / Linux / macOS:
   ```bash
   git clone https://github.com/pthom/northwind_psql.git
   ```

2. **Create the database and load the data**

   Windows (Command Prompt or PowerShell):
   ```
   createdb northwind
   psql -d northwind -f northwind_psql/northwind.sql
   ```

   WSL / Linux / macOS:
   ```bash
   createdb northwind
   psql -d northwind -f northwind_psql/northwind.sql
   ```

3. **Run the analytics queries**

   Windows:
   ```
   psql -d northwind -f sql/northwind_queries.sql
   ```

   WSL / Linux / macOS:
   ```bash
   psql -d northwind -f sql/northwind_queries.sql
   ```

### Setup — SQLite

1. **Download SQLite**

   **Windows:**
   - Go to <https://www.sqlite.org/download.html>
   - Under **Precompiled Binaries for Windows**, download `sqlite-tools-win-x64-*.zip`
   - Extract and place `sqlite3.exe` at `C:\sqlite\sqlite3.exe`

   **WSL / Linux:**
   ```bash
   sudo apt install sqlite3
   ```

   **macOS:**
   ```bash
   brew install sqlite
   ```

2. **Download the Northwind SQLite database**

   - Download the zip from <https://github.com/jpwhite3/northwind-SQLite3/releases>
   - Extract it and place `Northwind_small.sqlite` into the `sql/` folder of this project

3. **Open the database** — `Northwind_small.sqlite` lives inside the `sql/` folder, so the command is short on all platforms.

   Windows (Command Prompt):
   ```
   cd path\to\Unisource_trading\sql
   C:\sqlite\sqlite3.exe Northwind_small.sqlite
   ```

   WSL / Linux / macOS:
   ```bash
   cd path/to/Unisource_trading/sql
   sqlite3 Northwind_small.sqlite
   ```

4. **Run the queries** — inside the SQLite shell (same for all platforms):

   ```sql
   .read northwind_queries_sqlite.sql
   ```

   To exit:
   ```sql
   .quit
   ```

   > **Note:** Use `northwind_queries_sqlite.sql` (not `northwind_queries.sql`) — it has the correct table and column names for this dataset. SQLite does not support stored functions, so the `CREATE FUNCTION` block from the PostgreSQL version is omitted.

### What the queries do

| Query | Description |
|-------|-------------|
| **Query 1** | Total revenue per product category, sorted highest → lowest |
| **Query 2** | Top 10 customers by lifetime order value + their most-recent order date |
| **Query 3** | Orders that took more than 7 days to ship, labelled `DELAYED` |
| **Stored function** | `usp_get_delayed_orders(threshold_days)` — reusable wrapper around Query 3 with a configurable day threshold (PostgreSQL only) |

Please find the logic for the SQL queries in the northwind_queries.sql

### Test / verify (PostgreSQL)

```sql
-- After running northwind_queries.sql, sanity-check the stored function:
SELECT * FROM usp_get_delayed_orders();      -- default 7-day threshold
SELECT * FROM usp_get_delayed_orders(14);    -- stricter: only delays > 14 days
SELECT COUNT(*) FROM usp_get_delayed_orders(); -- quick row count
```

Expected: the default call returns every order where `days_to_ship > 7`, ordered worst-first.

---

## Repository layout

```
Unisource_trading/
├── README.md
├── currency/
│   ├── exchange_rate_report.py
│   ├── logs/
│   │   └── exchange_rate.log
│   └── reports/
│       └── exchange_rates_YYYYMMDD.csv
└── sql/
    ├── northwind_queries.sql         # PostgreSQL version
    └── northwind_queries_sqlite.sql  # SQLite version
```