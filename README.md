# Personal Expense & Budget Tracker
#### Video Demo: <URL HERE>
#### Description:

**Personal Expense & Budget Tracker** is a zero-dependency Python command-line application for recording daily income and expenses in a portable CSV ledger, browsing filtered transaction tables, generating monthly or all-time financial summaries, checking spending against budget thresholds, and forecasting month-end spending pace.

Many personal finance tools require heavy desktop software, cloud accounts, or proprietary databases. For anyone working in a terminal, logging an expense or checking monthly cash flow should take a single command without leaving the keyboard. By storing records in plain CSV format alongside strict input validation and smart analytics, the ledger stays lightweight, human-readable, and easy to inspect in any spreadsheet editor.

## Features

- **Transaction Logging (`add`):** Validates transaction type (`income` or `expense`), finite positive amounts, non-empty categories, and strict `YYYY-MM-DD` dates before appending to CSV.
- **Financial Summaries (`summary`):** Computes total income, total expense, net balance, and savings rate, plus a sorted category breakdown showing each category's percentage share and the top spending category.
- **Budget Threshold Alerts (`--budget`):** Classifies spending against a monthly limit as `OK` (`< 80%`), `Warning` (`80%–100%`), or `Exceeded` (`> 100%`).
- **Month-End Pace Forecasting:** Estimates daily average spending and projected month-end total for the active or past months, warning when current pace is projected to exceed the budget.
- **Filtered Ledger View (`list`):** Displays a clean, aligned transaction table sorted chronologically by date, with optional `--month`, `--type`, `--category` (case-insensitive), and `--limit` filters.
- **Fault-Tolerant CSV Parsing:** Safely skips malformed rows when reading edited CSV files and reports how many rows were skipped without crashing.

## Project Structure

### `project.py`
Implements `main()` and five public top-level functions at module scope using only the Python standard library:

1. **`add_transaction(file_path, tx_type, amount, category, date_str, note="")`**
   Validates the transaction type, positive finite numeric amount (explicitly rejecting booleans), non-empty category, and strict `YYYY-MM-DD` date. Creates parent directories and writes the CSV header (`date,type,amount,category,note`) automatically when initializing a new file.
2. **`summarize_transactions(file_path, month=None)`**
   Reads the ledger via `_read_ledger()`, optionally filters by `YYYY-MM`, and returns `total_income`, `total_expense`, `net_balance`, `by_category`, `savings_rate` (or `None` when total income is zero), and `skipped_rows`.
3. **`check_budget_status(spent, budget_limit)`**
   Evaluates spending against a positive budget limit and returns `"status"` (`"OK"`, `"Warning"`, or `"Exceeded"`) alongside `"percentage"`.
4. **`list_transactions(file_path, month=None, tx_type=None, category=None)`**
   Filters ledger rows by optional month, transaction type, and case-insensitive category, returning matching records sorted chronologically by date.
5. **`forecast_spending(spent, month, today=None)`**
   Computes `days_elapsed`, `days_in_month`, `daily_average`, and `projected` month-end spend using a linear daily pace. Supports an optional `today` parameter (`datetime.date`) for deterministic testing and rejects future months.

### `test_project.py`
Automated `pytest` suite with one dedicated test function per public top-level function in `project.py`:
- `test_add_transaction(tmp_path)`
- `test_summarize_transactions(tmp_path)` (including malformed CSV row tolerance)
- `test_check_budget_status()`
- `test_list_transactions(tmp_path)`
- `test_forecast_spending()`

### Other Repository Files
- **`requirements.txt`:** Lists `pytest` for running the automated test suite (the application itself requires no third-party runtime packages).
- **`.gitignore`:** Excludes Python cache artifacts, virtual environments, personal `.csv` ledgers, and OS/editor metadata.
- **`.github/workflows/tests.yml`:** GitHub Actions workflow that runs `pytest -v` on Python 3.12 for every push and pull request.

## Installation

Clone the repository and install the test dependency:

```bash
pip install -r requirements.txt
```

## Usage

Record income and expense transactions:

```bash
python project.py add --type income --amount 3000 --category Salary --date 2026-12-01 --note "Monthly paycheck"
python project.py add --type expense --amount 950 --category Rent --date 2026-12-01 --note "Apartment rent"
python project.py add --type expense --amount 145.75 --category Groceries --date 2026-12-05 --note "Weekly groceries"
python project.py add --type expense --amount 65.25 --category Utilities --date 2026-12-08 --note "Internet bill"
```

View a monthly summary with budget check and month-end forecast:

```bash
python project.py summary --month 2026-12 --budget 1200
```

Sample output:

```text
=== Financial Summary (2026-12) ===
Total Income : $3000.00
Total Expense: $1161.00
Net Balance  : $1839.00
Savings Rate : 61.30%

Expenses by Category:
  - Rent     : $950.00 (81.8%)
  - Groceries: $145.75 (12.6%)
  - Utilities: $65.25 (5.6%)

Top category: Rent

Budget Status: Warning (96.75% of $1200.00)
Daily average: $82.93  |  Projected month-end spend: $2570.79
Forecast: on pace to exceed budget by $1370.79
```

List recent or filtered transactions:

```bash
python project.py list --limit 3
python project.py list --type expense --category rent
```

Sample output (`list --limit 3`):

```text
Date        Type      Amount  Category   Note
---------------------------------------------
2026-12-01  expense  $950.00  Rent       Apartment rent
2026-12-05  expense  $145.75  Groceries  Weekly groceries
2026-12-08  expense   $65.25  Utilities  Internet bill

Showing 3 transaction(s).
```

## Testing

Run the automated test suite:

```bash
pytest test_project.py
```

## Design Choices

- **CSV Persistence over SQLite or JSON:** CSV files are universally portable, plain-text readable, and open directly in Excel or Google Sheets without export scripts.
- **`argparse` Subcommands:** Separating `add`, `summary`, and `list` gives users predictable flags, built-in `--help` documentation, and sensible defaults (`--file ledger.csv` and today's ISO date).
- **Strict Boundary Validation:** Rejecting Python booleans (`isinstance(True, int)`), `NaN`/`inf`, negative amounts, and malformed dates before writing prevents silent data corruption.
- **Tolerant Ledger Reading:** Because users may inspect or edit `ledger.csv` manually, `_read_ledger()` skips corrupted rows rather than crashing and surfaces a clear warning count on `stderr`.
- **Linear Pace Forecast & `today` Injection:** Projecting month-end spend via `(spent / days_elapsed) * days_in_month` provides actionable mid-month feedback while keeping `forecast_spending()` deterministic and unit-testable via an optional `today` date parameter.

---

Built as the final project for Harvard's CS50P.
