"""Personal Expense & Budget Tracker (CLI + CSV).

A zero-dependency command-line tool for recording income and expense
transactions in a portable CSV ledger, inspecting filtered transaction lists,
generating monthly or all-time financial summaries, evaluating budget limits,
and forecasting month-end spending pace.

Usage examples:
    python project.py add --type income --amount 3000 --category Salary
    python project.py add --type expense --amount 48.50 --category Groceries
    python project.py summary --month 2026-12 --budget 1200
    python project.py list --month 2026-12 --type expense --limit 10
"""

import argparse
import calendar
import csv
from datetime import date, datetime
import math
from pathlib import Path
import sys


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

FIELDNAMES = ["date", "type", "amount", "category", "note"]
VALID_TYPES = ("income", "expense")
DATE_FORMAT = "%Y-%m-%d"
MONTH_FORMAT = "%Y-%m"
WARNING_THRESHOLD = 80


# ---------------------------------------------------------------------------
# Private validation & CSV helpers
# ---------------------------------------------------------------------------

def _validate_finite_number(value, name):
    """Validate that a value is a finite int or float (excluding booleans).

    Args:
        value: Value to validate.
        name: Human-readable field name used in error messages.

    Returns:
        float: The validated finite number converted to float.

    Raises:
        ValueError: If value is a boolean, not int/float, or non-finite.
    """
    # Reject bool explicitly because isinstance(True, int) is True in Python.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    return float(value)


def _validate_date(date_str):
    """Validate a strict YYYY-MM-DD date string.

    Args:
        date_str: Candidate date string.

    Returns:
        str: The validated date string unchanged.

    Raises:
        ValueError: If date_str is not a valid 10-character YYYY-MM-DD date.
    """
    if not isinstance(date_str, str) or len(date_str) != 10:
        raise ValueError("Date must be in YYYY-MM-DD format.")
    try:
        datetime.strptime(date_str, DATE_FORMAT)
    except ValueError as exc:
        raise ValueError("Date must be in YYYY-MM-DD format.") from exc
    return date_str


def _parse_month(month):
    """Validate a strict YYYY-MM month string and return its year and month.

    Args:
        month: Candidate month string.

    Returns:
        tuple[int, int]: A (year, month_number) pair.

    Raises:
        ValueError: If month is not a valid 7-character YYYY-MM string.
    """
    if not isinstance(month, str) or len(month) != 7:
        raise ValueError("Month must be in YYYY-MM format.")
    try:
        parsed = datetime.strptime(month, MONTH_FORMAT)
    except ValueError as exc:
        raise ValueError("Month must be in YYYY-MM format.") from exc
    return parsed.year, parsed.month


def _read_ledger(file_path):
    """Read transactions from a CSV ledger, skipping malformed rows safely.

    Args:
        file_path: Path to the CSV ledger file.

    Returns:
        tuple[list[dict], int]: Parsed transaction dictionaries and the count of
            malformed rows skipped during reading. Returns ([], 0) if the file
            does not exist.
    """
    path = Path(file_path)
    if not path.exists():
        return [], 0

    rows = []
    skipped = 0

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            row_date = (raw.get("date") or "").strip()
            row_type = (raw.get("type") or "").strip().lower()
            raw_amount = (raw.get("amount") or "").strip()
            category = (raw.get("category") or "").strip()
            note = (raw.get("note") or "").strip()

            # Validate date and type before attempting numeric conversion.
            try:
                _validate_date(row_date)
            except ValueError:
                skipped += 1
                continue

            if row_type not in VALID_TYPES:
                skipped += 1
                continue

            try:
                amount = float(raw_amount)
            except ValueError:
                skipped += 1
                continue

            if not math.isfinite(amount) or amount <= 0:
                skipped += 1
                continue

            rows.append(
                {
                    "date": row_date,
                    "type": row_type,
                    "amount": amount,
                    "category": category,
                    "note": note,
                }
            )

    return rows, skipped


# ---------------------------------------------------------------------------
# Core domain functions
# ---------------------------------------------------------------------------

def add_transaction(file_path, tx_type, amount, category, date_str, note=""):
    """Validate a transaction and append it to the CSV ledger file.

    Args:
        file_path: Destination CSV ledger path (created if missing).
        tx_type: Transaction type, either "income" or "expense" (case-insensitive).
        amount: Positive finite numeric amount.
        category: Non-empty transaction category label.
        date_str: Transaction date in strict YYYY-MM-DD format.
        note: Optional descriptive note (defaults to "").

    Returns:
        dict: The normalized transaction record that was persisted.

    Raises:
        ValueError: If any input fails validation.
    """
    if not isinstance(tx_type, str):
        raise ValueError("Transaction type must be 'income' or 'expense'.")
    tx_type_clean = tx_type.strip().lower()
    if tx_type_clean not in VALID_TYPES:
        raise ValueError("Transaction type must be 'income' or 'expense'.")

    numeric_amount = _validate_finite_number(amount, "Amount")
    if numeric_amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    if not isinstance(category, str) or not category.strip():
        raise ValueError("Category must be a non-empty string.")
    category_clean = category.strip()

    _validate_date(date_str)

    if not isinstance(note, str):
        raise ValueError("Note must be a string.")
    note_clean = note.strip()

    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write the CSV header only when creating a new file or writing to an empty one.
    write_header = not path.exists() or path.stat().st_size == 0

    formatted_amount = f"{numeric_amount:.2f}"
    row = {
        "date": date_str,
        "type": tx_type_clean,
        "amount": formatted_amount,
        "category": category_clean,
        "note": note_clean,
    }

    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    return {
        "date": date_str,
        "type": tx_type_clean,
        "amount": round(numeric_amount, 2),
        "category": category_clean,
        "note": note_clean,
    }


def summarize_transactions(file_path, month=None):
    """Aggregate income, expenses, savings rate, and categories from a ledger.

    Args:
        file_path: Path to the CSV ledger file.
        month: Optional YYYY-MM filter string.

    Returns:
        dict: Summary containing total_income, total_expense, net_balance,
            by_category, savings_rate (or None when total_income is 0), and
            skipped_rows.

    Raises:
        ValueError: If month is provided in an invalid format.
    """
    if month is not None:
        _parse_month(month)

    rows, skipped = _read_ledger(file_path)
    if not rows:
        return {
            "total_income": 0.0,
            "total_expense": 0.0,
            "net_balance": 0.0,
            "by_category": {},
            "savings_rate": None,
            "skipped_rows": skipped,
        }

    total_income = 0.0
    total_expense = 0.0
    by_category = {}

    for row in rows:
        if month is not None and not row["date"].startswith(month):
            continue

        if row["type"] == "income":
            total_income += row["amount"]
        elif row["type"] == "expense":
            total_expense += row["amount"]
            category = row["category"]
            by_category[category] = round(by_category.get(category, 0.0) + row["amount"], 2)

    total_income = round(total_income, 2)
    total_expense = round(total_expense, 2)
    net_balance = round(total_income - total_expense, 2)
    savings_rate = round((net_balance / total_income) * 100, 2) if total_income > 0 else None

    return {
        "total_income": total_income,
        "total_expense": total_expense,
        "net_balance": net_balance,
        "by_category": by_category,
        "savings_rate": savings_rate,
        "skipped_rows": skipped,
    }


def check_budget_status(spent, budget_limit):
    """Evaluate spending against a positive budget limit.

    Args:
        spent: Non-negative finite spending total.
        budget_limit: Positive finite budget cap.

    Returns:
        dict: Contains "status" ("OK", "Warning", or "Exceeded") and
            "percentage" rounded to two decimal places.

    Raises:
        ValueError: If spent is negative, budget_limit is non-positive, or
            either argument is non-numeric / boolean / non-finite.
    """
    spent_val = _validate_finite_number(spent, "Spent amount")
    limit_val = _validate_finite_number(budget_limit, "Budget limit")

    if spent_val < 0:
        raise ValueError("Spent amount cannot be negative.")
    if limit_val <= 0:
        raise ValueError("Budget limit must be greater than zero.")

    percentage = round((spent_val / limit_val) * 100, 2)
    if percentage < WARNING_THRESHOLD:
        status = "OK"
    elif percentage <= 100:
        status = "Warning"
    else:
        status = "Exceeded"

    return {"status": status, "percentage": percentage}


def list_transactions(file_path, month=None, tx_type=None, category=None):
    """Return ledger transactions filtered by month, type, and/or category.

    Args:
        file_path: Path to the CSV ledger file.
        month: Optional YYYY-MM filter string.
        tx_type: Optional transaction type ("income" or "expense", case-insensitive).
        category: Optional category name matched case-insensitively.

    Returns:
        list[dict]: Matching transaction dictionaries sorted chronologically
            by date ascending (stable order for identical dates).

    Raises:
        ValueError: If month or tx_type is invalid.
    """
    if month is not None:
        _parse_month(month)

    type_filter = None
    if tx_type is not None:
        if not isinstance(tx_type, str):
            raise ValueError("Transaction type must be 'income' or 'expense'.")
        type_filter = tx_type.strip().lower()
        if type_filter not in VALID_TYPES:
            raise ValueError("Transaction type must be 'income' or 'expense'.")

    cat_filter = None
    if category is not None:
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Category filter must be a non-empty string.")
        cat_filter = category.strip().lower()

    rows, _ = _read_ledger(file_path)
    filtered = []

    for row in rows:
        if month is not None and not row["date"].startswith(month):
            continue
        if type_filter is not None and row["type"] != type_filter:
            continue
        if cat_filter is not None and row["category"].lower() != cat_filter:
            continue
        filtered.append(row)

    # Python's Timsort is stable, preserving insertion order within the same date.
    return sorted(filtered, key=lambda item: item["date"])


def forecast_spending(spent, month, today=None):
    """Project month-end spending using a linear daily pace.

    Args:
        spent: Non-negative finite spending recorded so far in the month.
        month: Target month in YYYY-MM format (current or past month).
        today: Reference datetime.date instance (defaults to date.today()).

    Returns:
        dict: Contains days_elapsed, days_in_month, daily_average, and
            projected month-end total rounded to two decimal places.

    Raises:
        ValueError: If spent is negative/invalid, month is malformed or in the
            future relative to today, or today is not a datetime.date.
    """
    spent_val = _validate_finite_number(spent, "Spent amount")
    if spent_val < 0:
        raise ValueError("Spent amount cannot be negative.")

    year, month_num = _parse_month(month)

    if today is None:
        today = date.today()
    elif not isinstance(today, date):
        raise ValueError("today must be a datetime.date instance.")

    days_in_month = calendar.monthrange(year, month_num)[1]
    if (year, month_num) > (today.year, today.month):
        raise ValueError("Cannot forecast a future month.")

    # Completed past months use every day in that month; the active month uses days elapsed so far.
    if (year, month_num) < (today.year, today.month):
        days_elapsed = days_in_month
    else:
        days_elapsed = today.day

    daily_average = spent_val / days_elapsed
    projected = daily_average * days_in_month

    return {
        "days_elapsed": days_elapsed,
        "days_in_month": days_in_month,
        "daily_average": round(daily_average, 2),
        "projected": round(projected, 2),
    }


# ---------------------------------------------------------------------------
# CLI presentation & argument parsing
# ---------------------------------------------------------------------------

def _print_summary(args):
    """Render the financial summary, category shares, budget check, and forecast."""
    summary = summarize_transactions(args.file, month=args.month)
    period = args.month if args.month else "All Time"

    print(f"=== Financial Summary ({period}) ===")
    print(f"Total Income : ${summary['total_income']:.2f}")
    print(f"Total Expense: ${summary['total_expense']:.2f}")
    print(f"Net Balance  : ${summary['net_balance']:.2f}")
    if summary["savings_rate"] is not None:
        print(f"Savings Rate : {summary['savings_rate']:.2f}%")
    else:
        print("Savings Rate : n/a (no income)")

    if summary["by_category"]:
        print("\nExpenses by Category:")
        sorted_cats = sorted(
            summary["by_category"].items(), key=lambda item: (-item[1], item[0])
        )
        width = max(len(name) for name, _ in sorted_cats)
        total_exp = summary["total_expense"]
        for category, total in sorted_cats:
            share = (total / total_exp * 100) if total_exp > 0 else 0.0
            print(f"  - {category:<{width}}: ${total:.2f} ({share:.1f}%)")
        print(f"\nTop category: {sorted_cats[0][0]}")
    else:
        print("\nExpenses by Category: (none)")

    if summary["skipped_rows"] > 0:
        print(
            f"Warning: skipped {summary['skipped_rows']} malformed row(s) in {args.file}.",
            file=sys.stderr,
        )

    if args.budget is not None:
        budget = check_budget_status(summary["total_expense"], args.budget)
        print(
            f"\nBudget Status: {budget['status']} "
            f"({budget['percentage']:.2f}% of ${args.budget:.2f})"
        )

    # Show linear month-end forecast when inspecting a current or past month.
    if args.month is not None:
        try:
            forecast = forecast_spending(summary["total_expense"], args.month)
        except ValueError:
            forecast = None

        if forecast is not None:
            print(
                f"Daily average: ${forecast['daily_average']:.2f}  |  "
                f"Projected month-end spend: ${forecast['projected']:.2f}"
            )
            if args.budget is not None:
                if forecast["projected"] <= args.budget:
                    print(
                        f"Forecast: on track (projected ${forecast['projected']:.2f} "
                        f"of ${args.budget:.2f})"
                    )
                else:
                    excess = round(forecast["projected"] - args.budget, 2)
                    print(f"Forecast: on pace to exceed budget by ${excess:.2f}")


def _print_list(args):
    """Render a formatted table of filtered transactions."""
    if args.limit is not None and args.limit <= 0:
        raise ValueError("Limit must be greater than zero.")

    rows = list_transactions(
        args.file,
        month=args.month,
        tx_type=args.tx_type,
        category=args.category,
    )
    if args.limit is not None:
        rows = rows[-args.limit:]

    if not rows:
        print("No transactions found.")
        return

    amount_strs = [f"${row['amount']:.2f}" for row in rows]
    amount_width = max(len("Amount"), *(len(s) for s in amount_strs))
    cat_width = max(len("Category"), *(len(row["category"]) for row in rows))

    header = (
        f"{'Date':<10}  {'Type':<7}  {'Amount':>{amount_width}}  "
        f"{'Category':<{cat_width}}  Note"
    )
    print(header)
    print("-" * len(header))

    for row, amount_str in zip(rows, amount_strs):
        print(
            f"{row['date']:<10}  {row['type']:<7}  {amount_str:>{amount_width}}  "
            f"{row['category']:<{cat_width}}  {row['note']}"
        )

    print(f"\nShowing {len(rows)} transaction(s).")


def _build_parser():
    """Build the CLI argument parser with 'add', 'summary', and 'list' subcommands."""
    parser = argparse.ArgumentParser(
        description="Personal Expense & Budget Tracker (CLI + CSV)"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand: add
    add_parser = subparsers.add_parser("add", help="Add a new income or expense transaction")
    add_parser.add_argument(
        "--file", default="ledger.csv", help="Path to CSV ledger (default: ledger.csv)"
    )
    add_parser.add_argument(
        "--type",
        dest="tx_type",
        required=True,
        choices=list(VALID_TYPES),
        help="Transaction type",
    )
    add_parser.add_argument(
        "--amount", required=True, type=float, help="Positive transaction amount"
    )
    add_parser.add_argument("--category", required=True, help="Transaction category")
    add_parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Transaction date in YYYY-MM-DD format (default: today)",
    )
    add_parser.add_argument("--note", default="", help="Optional transaction note")

    # Subcommand: summary
    summary_parser = subparsers.add_parser(
        "summary", help="Display financial summary, budget status, and spending forecast"
    )
    summary_parser.add_argument(
        "--file", default="ledger.csv", help="Path to CSV ledger (default: ledger.csv)"
    )
    summary_parser.add_argument(
        "--month", default=None, help="Optional month filter in YYYY-MM format"
    )
    summary_parser.add_argument(
        "--budget", type=float, default=None, help="Optional monthly expense budget limit"
    )

    # Subcommand: list
    list_parser = subparsers.add_parser(
        "list", help="List transactions sorted by date with optional filters"
    )
    list_parser.add_argument(
        "--file", default="ledger.csv", help="Path to CSV ledger (default: ledger.csv)"
    )
    list_parser.add_argument(
        "--month", default=None, help="Optional month filter in YYYY-MM format"
    )
    list_parser.add_argument(
        "--type",
        dest="tx_type",
        default=None,
        choices=list(VALID_TYPES),
        help="Optional transaction type filter",
    )
    list_parser.add_argument(
        "--category", default=None, help="Optional category filter (case-insensitive)"
    )
    list_parser.add_argument(
        "--limit", type=int, default=None, help="Show only the most recent N matching rows"
    )

    return parser


def main():
    """Entry point for the Personal Expense & Budget Tracker CLI."""
    parser = _build_parser()
    args = parser.parse_args()

    try:
        if args.command == "add":
            record = add_transaction(
                args.file,
                args.tx_type,
                args.amount,
                args.category,
                args.date,
                args.note,
            )
            note_suffix = f" ({record['note']})" if record["note"] else ""
            print(
                f"Recorded {record['type']}: ${record['amount']:.2f} "
                f"[{record['category']}] on {record['date']}{note_suffix} -> {args.file}"
            )
        elif args.command == "summary":
            _print_summary(args)
        elif args.command == "list":
            _print_list(args)
    except ValueError as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
