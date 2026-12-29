
import os
from datetime import date
from decimal import Decimal, InvalidOperation

import mysql.connector
from dotenv import load_dotenv

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv(
    "SECRET_KEY",
    "expense-tracker-development-key"
)


# DATABASE CONNECTION
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "expense_tracker"),
        port=int(os.getenv("DB_PORT", 3306))
    )


# HOME PAGE
@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# REGISTER PAGE
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 6:
            flash("Please enter all details. Password must have at least 6 characters.", "error")
            return render_template("register.html")

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            hashed_password = generate_password_hash(password)

            query = """
                INSERT INTO users (name, email, password)
                VALUES (%s, %s, %s)
            """

            cursor.execute(
                query,
                (name, email, hashed_password)
            )

            connection.commit()

            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))

        except mysql.connector.IntegrityError:
            if connection:
                connection.rollback()

            flash("Email already registered!", "error")

        except mysql.connector.Error as error:
            if connection:
                connection.rollback()

            print("Registration error:", error)
            flash("Database connection error.", "error")

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    return render_template("register.html")


# LOGIN PAGE
@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT * FROM users
                WHERE email = %s
            """

            cursor.execute(query, (email,))
            user = cursor.fetchone()

            if user and check_password_hash(user["password"], password):

                session.clear()
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]

                return redirect(url_for("dashboard"))

            flash("Invalid email or password!", "error")

        except mysql.connector.Error as error:

            print("Login error:", error)
            flash("Unable to connect to database.", "error")

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    return render_template("login.html")


# DASHBOARD PAGE
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        flash("Please login first.", "error")
        return redirect(url_for("login"))

    connection = None
    cursor = None

    income = 0
    expenses = 0
    recent = []
    chart_rows = []

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        user_id = session["user_id"]

        query = """
            SELECT
                COALESCE(
                    SUM(CASE WHEN transaction_type = 'income'
                    THEN amount ELSE 0 END), 0
                ) AS income,

                COALESCE(
                    SUM(CASE WHEN transaction_type = 'expense'
                    THEN amount ELSE 0 END), 0
                ) AS expenses

            FROM transactions
            WHERE user_id = %s
        """

        cursor.execute(query, (user_id,))
        totals = cursor.fetchone()

        income = float(totals["income"])
        expenses = float(totals["expenses"])

        cursor.execute("""
            SELECT *
            FROM transactions
            WHERE user_id = %s
            ORDER BY transaction_date DESC, id DESC
            LIMIT 6
        """, (user_id,))

        recent = cursor.fetchall()

        cursor.execute("""
            SELECT
                DATE_FORMAT(transaction_date, '%Y-%m') AS month,
                SUM(CASE WHEN transaction_type = 'income'
                    THEN amount ELSE 0 END) AS income,
                SUM(CASE WHEN transaction_type = 'expense'
                    THEN amount ELSE 0 END) AS expenses
            FROM transactions
            WHERE user_id = %s
            GROUP BY DATE_FORMAT(transaction_date, '%Y-%m')
            ORDER BY month DESC
            LIMIT 6
        """, (user_id,))

        chart_rows = list(reversed(cursor.fetchall()))

    except mysql.connector.Error as error:

        print("Dashboard error:", error)
        flash("Unable to load dashboard.", "error")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    balance = income - expenses

    return render_template(
        "dashboard.html",
        income=income,
        expenses=expenses,
        balance=balance,
        recent=recent,
        chart_rows=chart_rows
    )


# ADD TRANSACTION PAGE
@app.route("/add_transaction", methods=["GET", "POST"])
def add_transaction():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        try:
            amount = Decimal(request.form.get("amount", "0"))

            if not amount.is_finite() or amount <= 0:
                raise InvalidOperation

        except (InvalidOperation, ValueError):
            flash("Please enter a valid amount.", "error")
            return render_template(
                "add_transaction.html",
                today=date.today().isoformat()
            )

        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        transaction_type = request.form.get("transaction_type")
        transaction_date = request.form.get("transaction_date")

        if not category or transaction_type not in ("income", "expense") or not transaction_date:
            flash("Please fill in all required fields.", "error")

            return render_template(
                "add_transaction.html",
                today=date.today().isoformat()
            )

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor()

            query = """
                INSERT INTO transactions
                (
                    user_id,
                    amount,
                    category,
                    description,
                    transaction_type,
                    transaction_date
                )
                VALUES (%s, %s, %s, %s, %s, %s)
            """

            cursor.execute(
                query,
                (
                    session["user_id"],
                    amount,
                    category,
                    description,
                    transaction_type,
                    transaction_date
                )
            )

            connection.commit()

            flash("Transaction added successfully!", "success")

            return redirect(url_for("transactions"))

        except mysql.connector.Error as error:

            if connection:
                connection.rollback()

            print("Transaction error:", error)
            flash("Unable to save transaction.", "error")

        finally:
            if cursor:
                cursor.close()

            if connection and connection.is_connected():
                connection.close()

    return render_template(
        "add_transaction.html",
        today=date.today().isoformat()
    )


# TRANSACTION HISTORY
@app.route("/transactions")
def transactions():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None
    all_transactions = []

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM transactions
            WHERE user_id = %s
            ORDER BY transaction_date DESC, id DESC
        """, (session["user_id"],))

        all_transactions = cursor.fetchall()

    except mysql.connector.Error as error:

        print("Transaction history error:", error)
        flash("Unable to load transactions.", "error")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return render_template(
        "transactions.html",
        transactions=all_transactions
    )


# DELETE TRANSACTION
@app.route("/delete_transaction/<int:transaction_id>", methods=["POST"])
def delete_transaction(transaction_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM transactions
            WHERE id = %s AND user_id = %s
        """, (transaction_id, session["user_id"]))

        connection.commit()

        flash("Transaction deleted successfully.", "success")

    except mysql.connector.Error as error:

        if connection:
            connection.rollback()

        print("Delete error:", error)
        flash("Unable to delete transaction.", "error")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("transactions"))


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()

    flash("Logged out successfully.", "success")

    return redirect(url_for("login"))


# RUN APPLICATION
if __name__ == "__main__":
    app.run(debug=True)
