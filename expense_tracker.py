"""
Expense Tracker with SQLite Database
Full CRUD + Monthly Analytics CLI Application
"""

import sqlite3
import os
from datetime import datetime, date
from typing import Optional

DB_PATH = "expenses.db"

# ─────────────────────────────────────────────
#  DATABASE SETUP
# ─────────────────────────────────────────────

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_db():
    """Create normalized tables if they don't exist."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS categories (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                name     TEXT    NOT NULL UNIQUE,
                budget   REAL    NOT NULL DEFAULT 0.0
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER NOT NULL,
                amount      REAL    NOT NULL CHECK(amount > 0),
                description TEXT,
                expense_date DATE NOT NULL DEFAULT (date('now')),
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id)
                    ON DELETE RESTRICT
            );
        """)

        # Seed default categories if empty
        count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if count == 0:
            defaults = [
                ("Food & Dining",   8000),
                ("Transport",       3000),
                ("Entertainment",   2000),
                ("Utilities",       4000),
                ("Health",          3000),
                ("Shopping",        5000),
                ("Education",       2000),
                ("Other",           2000),
            ]
            conn.executemany(
                "INSERT INTO categories (name, budget) VALUES (?, ?)", defaults
            )
            print("  ✔  Default categories created.\n")


# ─────────────────────────────────────────────
#  CATEGORY OPERATIONS
# ─────────────────────────────────────────────

def list_categories():
    with get_connection() as conn:
        rows = conn.execute("SELECT id, name, budget FROM categories ORDER BY name").fetchall()
    return rows


def add_category(name: str, budget: float):
    with get_connection() as conn:
        conn.execute("INSERT INTO categories (name, budget) VALUES (?, ?)", (name, budget))
    print(f"  ✔  Category '{name}' added with budget ₹{budget:,.2f}.")


def update_category_budget(cat_id: int, new_budget: float):
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE categories SET budget = ? WHERE id = ?", (new_budget, cat_id)
        )
    if cur.rowcount:
        print(f"  ✔  Budget updated.")
    else:
        print("  ✘  Category not found.")


def delete_category(cat_id: int):
    with get_connection() as conn:
        try:
            conn.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
            print("  ✔  Category deleted.")
        except sqlite3.IntegrityError:
            print("  ✘  Cannot delete: category has existing expenses.")


# ─────────────────────────────────────────────
#  EXPENSE CRUD
# ─────────────────────────────────────────────

def add_expense(category_id: int, amount: float, description: str, expense_date: str):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO expenses (category_id, amount, description, expense_date)
               VALUES (?, ?, ?, ?)""",
            (category_id, amount, description, expense_date),
        )
    print(f"  ✔  Expense of ₹{amount:,.2f} added.")


def view_expenses(month: Optional[str] = None, category_id: Optional[int] = None):
    """month format: YYYY-MM"""
    query = """
        SELECT e.id, c.name AS category, e.amount, e.description, e.expense_date
        FROM expenses e
        JOIN categories c ON e.category_id = c.id
        WHERE 1=1
    """
    params = []
    if month:
        query += " AND strftime('%Y-%m', e.expense_date) = ?"
        params.append(month)
    if category_id:
        query += " AND e.category_id = ?"
        params.append(category_id)
    query += " ORDER BY e.expense_date DESC, e.id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return rows


def update_expense(expense_id: int, amount: float, description: str, expense_date: str):
    with get_connection() as conn:
        cur = conn.execute(
            """UPDATE expenses SET amount=?, description=?, expense_date=?
               WHERE id=?""",
            (amount, description, expense_date, expense_id),
        )
    if cur.rowcount:
        print("  ✔  Expense updated.")
    else:
        print("  ✘  Expense not found.")


def delete_expense(expense_id: int):
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM expenses WHERE id=?", (expense_id,))
    if cur.rowcount:
        print("  ✔  Expense deleted.")
    else:
        print("  ✘  Expense not found.")


# ─────────────────────────────────────────────
#  ANALYTICS
# ─────────────────────────────────────────────

def monthly_summary(month: str):
    """Returns per-category totals vs budget for a given YYYY-MM."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                c.name        AS category,
                c.budget      AS budget,
                COALESCE(SUM(e.amount), 0) AS total_spent,
                COUNT(e.id)   AS num_expenses
            FROM categories c
            LEFT JOIN expenses e
                ON e.category_id = c.id
                AND strftime('%Y-%m', e.expense_date) = ?
            GROUP BY c.id
            ORDER BY total_spent DESC
        """, (month,)).fetchall()
    return rows


def top_expenses(month: str, limit: int = 5):
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT e.id, c.name, e.amount, e.description, e.expense_date
            FROM expenses e
            JOIN categories c ON e.category_id = c.id
            WHERE strftime('%Y-%m', e.expense_date) = ?
            ORDER BY e.amount DESC
            LIMIT ?
        """, (month, limit)).fetchall()
    return rows


def yearly_trend(year: str):
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                strftime('%m', expense_date) AS month,
                SUM(amount) AS total
            FROM expenses
            WHERE strftime('%Y', expense_date) = ?
            GROUP BY month
            ORDER BY month
        """, (year,)).fetchall()
    return rows


# ─────────────────────────────────────────────
#  CLI HELPERS
# ─────────────────────────────────────────────

MONTH_NAMES = {
    "01":"Jan","02":"Feb","03":"Mar","04":"Apr",
    "05":"May","06":"Jun","07":"Jul","08":"Aug",
    "09":"Sep","10":"Oct","11":"Nov","12":"Dec",
}

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def header(title: str):
    print("\n" + "═" * 52)
    print(f"  💰  {title}")
    print("═" * 52)

def divider():
    print("─" * 52)

def prompt(msg: str) -> str:
    return input(f"  ▶  {msg}: ").strip()

def pick_category() -> Optional[int]:
    cats = list_categories()
    if not cats:
        print("  No categories found. Add one first.")
        return None
    print()
    for c in cats:
        print(f"    [{c['id']:>2}]  {c['name']:<22}  Budget: ₹{c['budget']:>8,.0f}")
    print()
    try:
        return int(prompt("Enter category ID"))
    except ValueError:
        print("  ✘  Invalid ID.")
        return None

def pick_date() -> str:
    raw = prompt(f"Date (YYYY-MM-DD) [Enter = today {date.today()}]")
    if not raw:
        return str(date.today())
    try:
        datetime.strptime(raw, "%Y-%m-%d")
        return raw
    except ValueError:
        print("  ✘  Invalid date. Using today.")
        return str(date.today())

def current_month() -> str:
    return datetime.now().strftime("%Y-%m")


# ─────────────────────────────────────────────
#  MENU HANDLERS
# ─────────────────────────────────────────────

def menu_add_expense():
    header("Add Expense")
    cat_id = pick_category()
    if not cat_id:
        return
    try:
        amount = float(prompt("Amount (₹)"))
        if amount <= 0:
            raise ValueError
    except ValueError:
        print("  ✘  Invalid amount.")
        return
    desc = prompt("Description (optional)")
    exp_date = pick_date()
    add_expense(cat_id, amount, desc, exp_date)


def menu_view_expenses():
    header("View Expenses")
    month_input = prompt(f"Month (YYYY-MM) [Enter = {current_month()}]")
    month = month_input if month_input else current_month()
    rows = view_expenses(month=month)
    if not rows:
        print(f"\n  No expenses found for {month}.")
        return
    print(f"\n  {'ID':<5} {'Category':<20} {'Amount':>10}  {'Date':<12}  Description")
    divider()
    total = 0
    for r in rows:
        desc = (r["description"] or "")[:25]
        print(f"  {r['id']:<5} {r['category']:<20} ₹{r['amount']:>9,.2f}  {r['expense_date']:<12}  {desc}")
        total += r["amount"]
    divider()
    print(f"  {'TOTAL':<26} ₹{total:>9,.2f}")


def menu_update_expense():
    header("Update Expense")
    try:
        eid = int(prompt("Expense ID to update"))
    except ValueError:
        print("  ✘  Invalid ID.")
        return
    rows = view_expenses()
    match = next((r for r in rows if r["id"] == eid), None)
    if not match:
        print("  ✘  Expense not found.")
        return
    print(f"\n  Current → ₹{match['amount']:,.2f}  |  {match['description']}  |  {match['expense_date']}")
    try:
        amount = float(prompt("New amount (₹)"))
    except ValueError:
        print("  ✘  Invalid amount.")
        return
    desc = prompt("New description")
    exp_date = pick_date()
    update_expense(eid, amount, desc, exp_date)


def menu_delete_expense():
    header("Delete Expense")
    try:
        eid = int(prompt("Expense ID to delete"))
    except ValueError:
        print("  ✘  Invalid ID.")
        return
    confirm = prompt(f"Delete expense #{eid}? (yes/no)")
    if confirm.lower() == "yes":
        delete_expense(eid)
    else:
        print("  Cancelled.")


def menu_monthly_analytics():
    header("Monthly Analytics")
    month_input = prompt(f"Month (YYYY-MM) [Enter = {current_month()}]")
    month = month_input if month_input else current_month()

    summary = monthly_summary(month)
    tops    = top_expenses(month)

    print(f"\n  📅  Summary for {month}\n")
    print(f"  {'Category':<22} {'Budget':>10}  {'Spent':>10}  {'Remaining':>10}  Status")
    divider()

    grand_budget = grand_spent = 0
    for r in summary:
        remaining = r["budget"] - r["total_spent"]
        status = "✅" if remaining >= 0 else "❌ Over"
        print(
            f"  {r['category']:<22} ₹{r['budget']:>9,.0f}  "
            f"₹{r['total_spent']:>9,.2f}  ₹{remaining:>9,.2f}  {status}"
        )
        grand_budget += r["budget"]
        grand_spent  += r["total_spent"]

    divider()
    grand_rem = grand_budget - grand_spent
    print(f"  {'TOTAL':<22} ₹{grand_budget:>9,.0f}  ₹{grand_spent:>9,.2f}  ₹{grand_rem:>9,.2f}")

    if tops:
        print(f"\n  🔥  Top {len(tops)} Expenses\n")
        for i, r in enumerate(tops, 1):
            print(f"  {i}. ₹{r['amount']:>8,.2f}  {r['category']:<18}  {r['description'] or ''}")


def menu_yearly_trend():
    header("Yearly Trend")
    year = prompt(f"Year [Enter = {datetime.now().year}]")
    if not year:
        year = str(datetime.now().year)

    rows = yearly_trend(year)
    if not rows:
        print(f"\n  No data for {year}.")
        return

    print(f"\n  📈  Monthly spending in {year}\n")
    max_val = max(r["total"] for r in rows) or 1
    bar_width = 30

    month_totals = {r["month"]: r["total"] for r in rows}
    annual = 0
    for m in [f"{i:02d}" for i in range(1, 13)]:
        total = month_totals.get(m, 0)
        annual += total
        bar = "█" * int((total / max_val) * bar_width)
        print(f"  {MONTH_NAMES[m]}  {bar:<30}  ₹{total:>10,.2f}")

    divider()
    print(f"  Annual Total: ₹{annual:,.2f}  |  Monthly Avg: ₹{annual/12:,.2f}")


def menu_manage_categories():
    while True:
        header("Manage Categories")
        print("  [1] View all categories")
        print("  [2] Add new category")
        print("  [3] Update category budget")
        print("  [4] Delete category")
        print("  [0] Back")
        choice = prompt("Choose")

        if choice == "1":
            cats = list_categories()
            print(f"\n  {'ID':<5} {'Name':<25} {'Budget':>10}")
            divider()
            for c in cats:
                print(f"  {c['id']:<5} {c['name']:<25} ₹{c['budget']:>9,.2f}")

        elif choice == "2":
            name = prompt("Category name")
            try:
                budget = float(prompt("Monthly budget (₹)"))
            except ValueError:
                print("  ✘  Invalid budget.")
                continue
            add_category(name, budget)

        elif choice == "3":
            cats = list_categories()
            for c in cats:
                print(f"  [{c['id']}] {c['name']} — ₹{c['budget']:,.2f}")
            try:
                cid = int(prompt("Category ID"))
                new_b = float(prompt("New budget (₹)"))
                update_category_budget(cid, new_b)
            except ValueError:
                print("  ✘  Invalid input.")

        elif choice == "4":
            cats = list_categories()
            for c in cats:
                print(f"  [{c['id']}] {c['name']}")
            try:
                cid = int(prompt("Category ID to delete"))
                delete_category(cid)
            except ValueError:
                print("  ✘  Invalid input.")

        elif choice == "0":
            break

        input("\n  Press Enter to continue...")


# ─────────────────────────────────────────────
#  MAIN MENU
# ─────────────────────────────────────────────

def main():
    initialize_db()
    while True:
        clear()
        print("""
╔══════════════════════════════════════════════════╗
║         💰  EXPENSE TRACKER  💰                  ║
║         Python + SQLite  |  CLI Edition          ║
╠══════════════════════════════════════════════════╣
║                                                  ║
║   EXPENSES                                       ║
║   [1]  Add Expense                               ║
║   [2]  View Expenses                             ║
║   [3]  Update Expense                            ║
║   [4]  Delete Expense                            ║
║                                                  ║
║   ANALYTICS                                      ║
║   [5]  Monthly Summary & Budget Status           ║
║   [6]  Yearly Spending Trend                     ║
║                                                  ║
║   SETTINGS                                       ║
║   [7]  Manage Categories & Budgets               ║
║                                                  ║
║   [0]  Exit                                      ║
╚══════════════════════════════════════════════════╝
        """)
        choice = prompt("Choose an option")

        if   choice == "1": menu_add_expense()
        elif choice == "2": menu_view_expenses()
        elif choice == "3": menu_update_expense()
        elif choice == "4": menu_delete_expense()
        elif choice == "5": menu_monthly_analytics()
        elif choice == "6": menu_yearly_trend()
        elif choice == "7": menu_manage_categories()
        elif choice == "0":
            print("\n  Goodbye! 👋\n")
            break
        else:
            print("  ✘  Invalid option.")

        if choice in {"1","2","3","4","5","6"}:
            input("\n  Press Enter to continue...")


if __name__ == "__main__":
    main()
