"""Pytest suite for CS50P Personal Expense & Budget Tracker.

Covers all public top-level functions in project.py:
- add_transaction
- summarize_transactions (including malformed CSV row tolerance)
- check_budget_status
- list_transactions
- forecast_spending
"""

import csv
from datetime import date
import pytest

from project import (
    add_transaction,
    check_budget_status,
    forecast_spending,
    list_transactions,
    summarize_transactions,
)


def test_add_transaction(tmp_path):
    """Verify valid CSV writes, header creation, and ValueError validation."""
    ledger = tmp_path / "ledger.csv"

    first = add_transaction(
        ledger, "income", 2500, "Salary", "2026-12-01", "Monthly paycheck"
    )
    second = add_transaction(
        ledger, "EXPENSE", 45.5, "Groceries", "2026-12-02", "Market"
    )

    assert first == {
        "date": "2026-12-01",
        "type": "income",
        "amount": 2500.0,
        "category": "Salary",
        "note": "Monthly paycheck",
    }
    assert second["type"] == "expense"
    assert second["amount"] == 45.5

    with ledger.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))

    assert rows[0] == ["date", "type", "amount", "category", "note"]
    assert len(rows) == 3
    assert rows[1] == ["2026-12-01", "income", "2500.00", "Salary", "Monthly paycheck"]
    assert rows[2] == ["2026-12-02", "expense", "45.50", "Groceries", "Market"]

    # Reject invalid transaction types, amounts, categories, and date formats.
    with pytest.raises(ValueError):
        add_transaction(ledger, "transfer", 50, "Bank", "2026-12-03")
    with pytest.raises(ValueError):
        add_transaction(ledger, "expense", -10, "Food", "2026-12-03")
    with pytest.raises(ValueError):
        add_transaction(ledger, "expense", 0, "Food", "2026-12-03")
    with pytest.raises(ValueError):
        add_transaction(ledger, "expense", True, "Food", "2026-12-03")
    with pytest.raises(ValueError):
        add_transaction(ledger, "expense", 15, "   ", "2026-12-03")
    with pytest.raises(ValueError):
        add_transaction(ledger, "expense", 15, "Food", "2026/12/03")
    with pytest.raises(ValueError):
        add_transaction(ledger, "expense", 15, "Food", "2026-13-01")


def test_summarize_transactions(tmp_path):
    """Verify missing files, all-time/monthly aggregation, savings rate, and bad rows."""
    missing_ledger = tmp_path / "missing.csv"
    assert summarize_transactions(missing_ledger) == {
        "total_income": 0.0,
        "total_expense": 0.0,
        "net_balance": 0.0,
        "by_category": {},
        "savings_rate": None,
        "skipped_rows": 0,
    }

    ledger = tmp_path / "ledger.csv"
    add_transaction(ledger, "income", 3000, "Salary", "2026-11-01")
    add_transaction(ledger, "expense", 120.25, "Food", "2026-11-05")
    add_transaction(ledger, "income", 3200, "Salary", "2026-12-01")
    add_transaction(ledger, "expense", 85.5, "Food", "2026-12-03")
    add_transaction(ledger, "expense", 14.5, "Food", "2026-12-06")
    add_transaction(ledger, "expense", 900, "Rent", "2026-12-02")

    all_time = summarize_transactions(ledger)
    assert all_time == {
        "total_income": 6200.0,
        "total_expense": 1120.25,
        "net_balance": 5079.75,
        "by_category": {"Food": 220.25, "Rent": 900.0},
        "savings_rate": 81.93,
        "skipped_rows": 0,
    }

    december = summarize_transactions(ledger, month="2026-12")
    assert december == {
        "total_income": 3200.0,
        "total_expense": 1000.0,
        "net_balance": 2200.0,
        "by_category": {"Food": 100.0, "Rent": 900.0},
        "savings_rate": 68.75,
        "skipped_rows": 0,
    }

    with pytest.raises(ValueError):
        summarize_transactions(ledger, month="2026-13")
    with pytest.raises(ValueError):
        summarize_transactions(ledger, month="2026-12-01")
    with pytest.raises(ValueError):
        summarize_transactions(ledger, month="December")

    # Verify malformed CSV rows are skipped gracefully and counted.
    dirty_ledger = tmp_path / "dirty.csv"
    with dirty_ledger.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "type", "amount", "category", "note"])
        writer.writerow(["2026-12-01", "income", "100.00", "Bonus", "Valid"])
        writer.writerow(["2026-12-02", "expense", "abc", "Food", "Bad amount"])
        writer.writerow(["2026/12/02", "expense", "25.00", "Food", "Bad date"])
        writer.writerow(["2026-12-03", "transfer", "50.00", "Bank", "Bad type"])
        writer.writerow(["2026-12-04", "expense", "40.00", "Food", "Valid"])

    dirty_summary = summarize_transactions(dirty_ledger)
    assert dirty_summary["total_income"] == 100.0
    assert dirty_summary["total_expense"] == 40.0
    assert dirty_summary["net_balance"] == 60.0
    assert dirty_summary["savings_rate"] == 60.0
    assert dirty_summary["skipped_rows"] == 3


def test_check_budget_status():
    """Verify OK, Warning, Exceeded thresholds and invalid input errors."""
    assert check_budget_status(0, 1000) == {"status": "OK", "percentage": 0.0}
    assert check_budget_status(799.9, 1000) == {"status": "OK", "percentage": 79.99}
    assert check_budget_status(800, 1000) == {"status": "Warning", "percentage": 80.0}
    assert check_budget_status(1000, 1000) == {"status": "Warning", "percentage": 100.0}
    assert check_budget_status(1050, 1000) == {"status": "Exceeded", "percentage": 105.0}

    with pytest.raises(ValueError):
        check_budget_status(-1, 500)
    with pytest.raises(ValueError):
        check_budget_status(100, 0)
    with pytest.raises(ValueError):
        check_budget_status(100, -500)
    with pytest.raises(ValueError):
        check_budget_status(True, 500)
    with pytest.raises(ValueError):
        check_budget_status(100, False)
    with pytest.raises(ValueError):
        check_budget_status("100", 500)


def test_list_transactions(tmp_path):
    """Verify chronological sorting, filtering, missing files, and filter errors."""
    missing = tmp_path / "missing.csv"
    assert list_transactions(missing) == []

    ledger = tmp_path / "ledger.csv"
    # Insert out of chronological order to verify sorting by date.
    add_transaction(ledger, "expense", 40, "Food", "2026-12-10", "Dinner")
    add_transaction(ledger, "income", 3000, "Salary", "2026-12-01", "Paycheck")
    add_transaction(ledger, "expense", 25, "Food", "2026-11-28", "Lunch")
    add_transaction(ledger, "expense", 950, "Rent", "2026-12-01", "Apartment")

    all_rows = list_transactions(ledger)
    assert [row["date"] for row in all_rows] == [
        "2026-11-28",
        "2026-12-01",
        "2026-12-01",
        "2026-12-10",
    ]

    dec_food_expenses = list_transactions(
        ledger, month="2026-12", tx_type="EXPENSE", category="food"
    )
    assert len(dec_food_expenses) == 1
    assert dec_food_expenses[0]["note"] == "Dinner"
    assert dec_food_expenses[0]["amount"] == 40.0

    with pytest.raises(ValueError):
        list_transactions(ledger, tx_type="transfer")
    with pytest.raises(ValueError):
        list_transactions(ledger, month="2026-13")


def test_forecast_spending():
    """Verify linear spending pace projections and input validation."""
    # Active month: 10 days elapsed out of 31 in December 2026.
    assert forecast_spending(300, "2026-12", today=date(2026, 12, 10)) == {
        "days_elapsed": 10,
        "days_in_month": 31,
        "daily_average": 30.0,
        "projected": 930.0,
    }

    # Completed past month: uses full 30 days of November.
    assert forecast_spending(600, "2026-11", today=date(2026, 12, 10)) == {
        "days_elapsed": 30,
        "days_in_month": 30,
        "daily_average": 20.0,
        "projected": 600.0,
    }

    # Non-leap February with zero spending.
    assert forecast_spending(0, "2026-02", today=date(2026, 2, 1)) == {
        "days_elapsed": 1,
        "days_in_month": 28,
        "daily_average": 0.0,
        "projected": 0.0,
    }

    # Reject future months, negative/boolean amounts, bad months, and non-date today values.
    with pytest.raises(ValueError):
        forecast_spending(100, "2027-01", today=date(2026, 12, 10))
    with pytest.raises(ValueError):
        forecast_spending(-50, "2026-12", today=date(2026, 12, 10))
    with pytest.raises(ValueError):
        forecast_spending(True, "2026-12", today=date(2026, 12, 10))
    with pytest.raises(ValueError):
        forecast_spending(100, "2026-13", today=date(2026, 12, 10))
    with pytest.raises(ValueError):
        forecast_spending(100, "2026-12", today="2026-12-10")
