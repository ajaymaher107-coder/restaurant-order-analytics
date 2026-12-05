from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime, timedelta
import pymysql
from database import get_db_connection

app = Flask(__name__)
app.secret_key = "restaurant_secret_key"


# =========================================================================
# WEB UI ROUTES (HTML PAGES)
# =========================================================================

# 1. POS BILLING HOME PAGE (Display Menu + Place Order)
@app.route("/")
def index():
    scid = request.args.get("scid", type=int)
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT sc.scid, sc.name, c.cname AS category
                FROM sub_category sc
                JOIN category c ON sc.cat_id = c.cat_id
                ORDER BY sc.scid
            """)
            sub_categories = cursor.fetchall()

            cursor.execute("SELECT * FROM customer ORDER BY cname")
            customers = cursor.fetchall()

            if scid:
                cursor.execute(
                    "SELECT * FROM menu WHERE is_available = TRUE AND scid = %s ORDER BY mid",
                    (scid,)
                )
            else:
                cursor.execute("SELECT * FROM menu WHERE is_available = TRUE ORDER BY mid")
            menu_items = cursor.fetchall()

            for item in menu_items:
                item["price"] = float(item["price"])

        return render_template(
            "index.html",
            menu_items=menu_items,
            sub_categories=sub_categories,
            customers=customers,
            selected_scid=scid
        )
    finally:
        conn.close()


# Register New Customer from Sidebar Form
@app.route("/add_customer", methods=["POST"])
def add_customer():
    cname = request.form.get("cname", "").strip()
    ph = request.form.get("ph", "").strip()
    email = request.form.get("email", "").strip() or None

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT cid FROM customer WHERE ph = %s", (ph,))
            if cursor.fetchone():
                flash("Phone number already registered!", "danger")
                return redirect(url_for("index"))

            cursor.execute(
                "INSERT INTO customer (cname, ph, email) VALUES (%s, %s, %s)",
                (cname, ph, email)
            )
            conn.commit()
            flash(f"Customer '{cname}' registered successfully!", "success")
    except pymysql.MySQLError as e:
        conn.rollback()
        flash(f"Database error: {e}", "danger")
    finally:
        conn.close()

    return redirect(url_for("index"))


# 5. PLACE ORDER (FROM POS WEB FORM)
@app.route("/place_order", methods=["POST"])
def place_order_web():
    cid = request.form.get("cid", type=int)
    payment_method = request.form.get("payment_method", "UPI")
    order_status = "Unpaid" if payment_method == "Pending" else "Paid"

    items = []
    for key, value in request.form.items():
        if key.startswith("qty_") and value:
            qty = int(value)
            if qty > 0:
                mid = int(key.split("_")[1])
                items.append((mid, qty))

    if not items:
        flash("Please select at least 1 dish quantity to place an order!", "warning")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                "INSERT INTO orders (order_dt, cid, amt, payment_method, order_status) VALUES (%s, %s, %s, %s, %s)",
                (now_dt, cid, 0.0, payment_method, order_status)
            )
            new_order_id = cursor.lastrowid
            total_amount = 0.0

            for mid, qty in items:
                cursor.execute("SELECT price, is_available FROM menu WHERE mid = %s", (mid,))
                dish = cursor.fetchone()
                if not dish or not dish["is_available"]:
                    conn.rollback()
                    flash(f"Dish ID #{mid} is unavailable.", "danger")
                    return redirect(url_for("index"))

                total_amount += float(dish["price"]) * qty
                cursor.execute(
                    "INSERT INTO order_item (mid, qty, order_id) VALUES (%s, %s, %s)",
                    (mid, qty, new_order_id)
                )

            cursor.execute("UPDATE orders SET amt = %s WHERE order_id = %s", (round(total_amount, 2), new_order_id))
            conn.commit()
            return redirect(url_for("view_receipt", order_id=new_order_id))
    except pymysql.MySQLError as e:
        conn.rollback()
        flash(f"Order failed: {e}", "danger")
        return redirect(url_for("index"))
    finally:
        conn.close()


# 6. PRINT BILL / RECEIPT PAGE
@app.route("/receipt/<int:order_id>")
def view_receipt(order_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT o.*, c.cname, c.ph, c.email
                FROM orders o
                JOIN customer c ON o.cid = c.cid
                WHERE o.order_id = %s
            """, (order_id,))
            order = cursor.fetchone()

            if not order:
                flash(f"Order #{order_id} not found!", "danger")
                return redirect(url_for("index"))

            order["amt"] = float(order["amt"])
            order["order_dt"] = str(order["order_dt"])

            cursor.execute("""
                SELECT oi.oid, m.mid, m.name, oi.qty, m.price, (oi.qty * m.price) AS subtotal
                FROM order_item oi
                JOIN menu m ON oi.mid = m.mid
                WHERE oi.order_id = %s
            """, (order_id,))
            items = cursor.fetchall()
            for it in items:
                it["price"] = float(it["price"])
                it["subtotal"] = float(it["subtotal"])

        return render_template("receipt.html", order=order, items=items)
    finally:
        conn.close()


# 1, 2, 3, 4. MANAGE MENU PAGE (Display, Add, Update, Delete Food)
@app.route("/manage-menu")
def manage_menu():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT m.mid, m.name, m.scid, sc.name AS sub_category,
                       c.cname AS category, m.price, m.is_available
                FROM menu m
                JOIN sub_category sc ON m.scid = sc.scid
                JOIN category c ON sc.cat_id = c.cat_id
                ORDER BY m.mid DESC
            """)
            menu_items = cursor.fetchall()
            for item in menu_items:
                item["price"] = float(item["price"])
                item["is_available"] = bool(item["is_available"])

            cursor.execute("""
                SELECT sc.scid, sc.name, c.cname AS category
                FROM sub_category sc
                JOIN category c ON sc.cat_id = c.cat_id
                ORDER BY sc.scid
            """)
            sub_categories = cursor.fetchall()

        return render_template("manage_menu.html", menu_items=menu_items, sub_categories=sub_categories)
    finally:
        conn.close()


@app.route("/menu/add", methods=["POST"])
def add_food_web():
    name = request.form.get("name", "").strip()
    scid = request.form.get("scid", type=int)
    price = request.form.get("price", type=float)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO menu (name, scid, price, is_available) VALUES (%s, %s, %s, TRUE)",
                (name, scid, price)
            )
            conn.commit()
            flash(f"Dish '{name}' added to menu!", "success")
    except pymysql.MySQLError as e:
        conn.rollback()
        flash(f"Error adding dish: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for("manage_menu"))


@app.route("/menu/update/<int:mid>", methods=["POST"])
def update_food_web(mid):
    name = request.form.get("name", "").strip()
    price = request.form.get("price", type=float)
    is_available = request.form.get("is_available") == "1"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE menu SET name = %s, price = %s, is_available = %s WHERE mid = %s",
                (name, price, is_available, mid)
            )
            conn.commit()
            flash(f"Dish #{mid} updated!", "success")
    except pymysql.MySQLError as e:
        conn.rollback()
        flash(f"Error updating dish: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for("manage_menu"))


@app.route("/menu/delete/<int:mid>", methods=["POST"])
def delete_food_web(mid):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS cnt FROM order_item WHERE mid = %s", (mid,))
            if cursor.fetchone()["cnt"] > 0:
                cursor.execute("UPDATE menu SET is_available = FALSE WHERE mid = %s", (mid,))
                conn.commit()
                flash(f"Dish #{mid} has past order history, so it was marked Unavailable.", "warning")
            else:
                cursor.execute("DELETE FROM menu WHERE mid = %s", (mid,))
                conn.commit()
                flash(f"Dish #{mid} deleted permanently.", "success")
    except pymysql.MySQLError as e:
        conn.rollback()
        flash(f"Error deleting dish: {e}", "danger")
    finally:
        conn.close()
    return redirect(url_for("manage_menu"))


# 7 & 8. VIEW ORDERS & PROCESS PAYMENT PAGE
@app.route("/orders")
def view_orders_page():
    status_filter = request.args.get("status", "")
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if status_filter:
                cursor.execute("""
                    SELECT o.*, c.cname, c.ph
                    FROM orders o
                    JOIN customer c ON o.cid = c.cid
                    WHERE o.order_status = %s
                    ORDER BY o.order_id DESC LIMIT 100
                """, (status_filter,))
            else:
                cursor.execute("""
                    SELECT o.*, c.cname, c.ph
                    FROM orders o
                    JOIN customer c ON o.cid = c.cid
                    ORDER BY o.order_id DESC LIMIT 100
                """)
            orders = cursor.fetchall()
            for o in orders:
                o["amt"] = float(o["amt"])
                o["order_dt"] = str(o["order_dt"])

        return render_template("orders.html", orders=orders, status_filter=status_filter)
    finally:
        conn.close()


@app.route("/orders/<int:order_id>/pay", methods=["POST"])
def process_payment_web(order_id):
    payment_method = request.form.get("payment_method", "UPI")
    next_page = request.form.get("next", url_for("view_orders_page"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE orders SET payment_method = %s, order_status = 'Paid' WHERE order_id = %s",
                (payment_method, order_id)
            )
            conn.commit()
            flash(f"Payment recorded via {payment_method}! Order #{order_id} is now Paid.", "success")
    except pymysql.MySQLError as e:
        conn.rollback()
        flash(f"Payment error: {e}", "danger")
    finally:
        conn.close()
    return redirect(next_page)


# 9. OWNER SALES REPORT & ANALYTICS DASHBOARD
@app.route("/dashboard")
def dashboard():
    period = request.args.get("period", "1m")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            now = datetime.now()
            today_start = now.strftime("%Y-%m-%d 00:00:00")

            # Today's Sale
            cursor.execute("""
                SELECT COALESCE(SUM(amt), 0) AS today_sale, COUNT(order_id) AS today_orders
                FROM orders WHERE order_dt >= %s
            """, (today_start,))
            today_row = cursor.fetchone()

            # Last 7 Days Graph
            seven_days_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d 00:00:00")
            cursor.execute("""
                SELECT DATE(order_dt) AS sale_day, SUM(amt) AS daily_total
                FROM orders WHERE order_dt >= %s
                GROUP BY DATE(order_dt) ORDER BY sale_day ASC
            """, (seven_days_ago,))
            last_7d_rows = cursor.fetchall()

            # Menu Counts
            cursor.execute("SELECT COUNT(mid) AS total FROM menu")
            total_menu_items = cursor.fetchone()["total"]
            cursor.execute("SELECT COUNT(mid) AS active FROM menu WHERE is_available = TRUE")
            active_menu_items = cursor.fetchone()["active"]

            # Period Filter Range
            if period == "custom" and start_date and end_date:
                filter_start = f"{start_date} 00:00:00"
                filter_end = f"{end_date} 23:59:59"
                period_label = f"Custom ({start_date} to {end_date})"
            elif period == "6m":
                filter_start = (now - timedelta(days=180)).strftime("%Y-%m-%d 00:00:00")
                filter_end = now.strftime("%Y-%m-%d 23:59:59")
                period_label = "Last 6 Months"
            elif period == "1y":
                filter_start = (now - timedelta(days=365)).strftime("%Y-%m-%d 00:00:00")
                filter_end = now.strftime("%Y-%m-%d 23:59:59")
                period_label = "Last 1 Year"
            else:
                filter_start = (now - timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")
                filter_end = now.strftime("%Y-%m-%d 23:59:59")
                period_label = "Last Month (30 Days)"

            # Top 5 Selling Dishes
            cursor.execute("""
                SELECT m.name, SUM(oi.qty) AS qty_sold, SUM(oi.qty * m.price) AS revenue
                FROM order_item oi
                JOIN menu m ON m.mid = oi.mid
                JOIN orders o ON o.order_id = oi.order_id
                WHERE o.order_dt BETWEEN %s AND %s
                GROUP BY m.mid, m.name
                ORDER BY qty_sold DESC LIMIT 5
            """, (filter_start, filter_end))
            top_dishes_rows = cursor.fetchall()

            # Period Summary KPIs
            cursor.execute("""
                SELECT COALESCE(SUM(amt), 0) AS total_sale,
                       COUNT(order_id) AS total_orders,
                       COALESCE(AVG(amt), 0) AS avg_bill
                FROM orders WHERE order_dt BETWEEN %s AND %s
            """, (filter_start, filter_end))
            period_kpi = cursor.fetchone()

            # Category-wise Revenue
            cursor.execute("""
                SELECT c.cname, SUM(oi.qty * m.price) AS cat_rev
                FROM category c
                JOIN sub_category sc ON c.cat_id = sc.cat_id
                JOIN menu m ON sc.scid = m.scid
                JOIN order_item oi ON m.mid = oi.mid
                JOIN orders o ON o.order_id = oi.order_id
                WHERE o.order_dt BETWEEN %s AND %s
                GROUP BY c.cat_id, c.cname ORDER BY cat_rev DESC
            """, (filter_start, filter_end))
            cat_rows = cursor.fetchall()

            # Payment Mode Split
            cursor.execute("""
                SELECT payment_method, SUM(amt) AS total
                FROM orders WHERE order_dt BETWEEN %s AND %s
                GROUP BY payment_method
            """, (filter_start, filter_end))
            pay_rows = cursor.fetchall()

            data = {
                "today_sale": float(today_row["today_sale"]),
                "today_orders": int(today_row["today_orders"]),
                "last_7d_labels": [str(r["sale_day"]) for r in last_7d_rows],
                "last_7d_values": [float(r["daily_total"]) for r in last_7d_rows],
                "total_menu_items": total_menu_items,
                "active_menu_items": active_menu_items,
                "most_selling_dish": top_dishes_rows[0]["name"] if top_dishes_rows else "N/A",
                "most_selling_qty": int(top_dishes_rows[0]["qty_sold"]) if top_dishes_rows else 0,
                "period_label": period_label,
                "period_sale": float(period_kpi["total_sale"]),
                "period_orders": int(period_kpi["total_orders"]),
                "avg_order_value": float(period_kpi["avg_bill"]),
                "top_5_dishes": [
                    {"name": r["name"], "qty": int(r["qty_sold"]), "revenue": float(r["revenue"])}
                    for r in top_dishes_rows
                ],
                "category_sales": {r["cname"]: float(r["cat_rev"]) for r in cat_rows},
                "payment_split": {r["payment_method"]: float(r["total"]) for r in pay_rows}
            }

        return render_template(
            "dashboard.html",
            data=data,
            period=period,
            start_date=start_date,
            end_date=end_date
        )
    finally:
        conn.close()


# =========================================================================
# JSON REST API ENDPOINTS (ALL 9 FEATURES FOR POSTMAN / API TESTING)
# =========================================================================

@app.route("/api/menu", methods=["GET"])
def api_get_menu():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT m.mid, m.name, sc.name AS sub_category, c.cname AS category, m.price, m.is_available
                FROM menu m
                JOIN sub_category sc ON m.scid = sc.scid
                JOIN category c ON sc.cat_id = c.cat_id
                WHERE m.is_available = TRUE ORDER BY m.mid
            """)
            items = cursor.fetchall()
            for it in items:
                it["price"] = float(it["price"])
            return jsonify(items), 200
    finally:
        conn.close()


@app.route("/api/menu", methods=["POST"])
def api_add_food():
    data = request.get_json() or {}
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO menu (name, scid, price, is_available) VALUES (%s, %s, %s, TRUE)",
                (data["name"], int(data["scid"]), float(data["price"]))
            )
            conn.commit()
            return jsonify({"message": "Food added", "mid": cursor.lastrowid}), 201
    finally:
        conn.close()


@app.route("/api/menu/<int:mid>", methods=["PUT"])
def api_update_food(mid):
    data = request.get_json() or {}
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM menu WHERE mid = %s", (mid,))
            existing = cursor.fetchone()
            if not existing:
                return jsonify({"error": "Dish not found"}), 404

            cursor.execute(
                "UPDATE menu SET name = %s, price = %s, is_available = %s WHERE mid = %s",
                (
                    data.get("name", existing["name"]),
                    float(data.get("price", existing["price"])),
                    bool(data.get("is_available", existing["is_available"])),
                    mid
                )
            )
            conn.commit()
            return jsonify({"message": f"Menu #{mid} updated"}), 200
    finally:
        conn.close()


@app.route("/api/menu/<int:mid>", methods=["DELETE"])
def api_delete_food(mid):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS cnt FROM order_item WHERE mid = %s", (mid,))
            if cursor.fetchone()["cnt"] > 0:
                cursor.execute("UPDATE menu SET is_available = FALSE WHERE mid = %s", (mid,))
                conn.commit()
                return jsonify({"message": "Dish linked to past orders; marked unavailable"}), 200

            cursor.execute("DELETE FROM menu WHERE mid = %s", (mid,))
            conn.commit()
            return jsonify({"message": f"Menu #{mid} deleted"}), 200
    finally:
        conn.close()


@app.route("/api/orders", methods=["GET", "POST"])
def api_orders():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if request.method == "GET":
                cursor.execute("""
                    SELECT o.*, c.cname FROM orders o
                    JOIN customer c ON o.cid = c.cid
                    ORDER BY o.order_id DESC LIMIT 50
                """)
                rows = cursor.fetchall()
                for r in rows:
                    r["amt"] = float(r["amt"])
                    r["order_dt"] = str(r["order_dt"])
                return jsonify(rows), 200

            data = request.get_json() or {}
            now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            pay_mode = data.get("payment_method", "Pending")
            status = "Unpaid" if pay_mode == "Pending" else "Paid"

            cursor.execute(
                "INSERT INTO orders (order_dt, cid, amt, payment_method, order_status) VALUES (%s, %s, %s, %s, %s)",
                (now_dt, int(data["cid"]), 0.0, pay_mode, status)
            )
            oid = cursor.lastrowid
            total = 0.0
            for it in data.get("items", []):
                cursor.execute("SELECT price FROM menu WHERE mid = %s", (int(it["mid"]),))
                dish = cursor.fetchone()
                total += float(dish["price"]) * int(it["qty"])
                cursor.execute("INSERT INTO order_item (mid, qty, order_id) VALUES (%s, %s, %s)", (int(it["mid"]), int(it["qty"]), oid))

            cursor.execute("UPDATE orders SET amt = %s WHERE order_id = %s", (round(total, 2), oid))
            conn.commit()
            return jsonify({"message": "Order created", "order_id": oid, "amt": round(total, 2)}), 201
    finally:
        conn.close()


@app.route("/api/orders/<int:order_id>/bill", methods=["GET"])
def api_print_bill(order_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM orders WHERE order_id = %s", (order_id,))
            order = cursor.fetchone()
            if not order:
                return jsonify({"error": "Order not found"}), 404
            cursor.execute("""
                SELECT m.name, oi.qty, m.price, (oi.qty * m.price) AS subtotal
                FROM order_item oi JOIN menu m ON oi.mid = m.mid WHERE oi.order_id = %s
            """, (order_id,))
            items = cursor.fetchall()
            for it in items:
                it["price"] = float(it["price"])
                it["subtotal"] = float(it["subtotal"])
            order["amt"] = float(order["amt"])
            order["order_dt"] = str(order["order_dt"])
            return jsonify({"order": order, "items": items}), 200
    finally:
        conn.close()


@app.route("/api/orders/<int:order_id>/pay", methods=["PUT"])
def api_pay_order(order_id):
    data = request.get_json() or {}
    mode = data.get("payment_method", "UPI")
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE orders SET payment_method = %s, order_status = 'Paid' WHERE order_id = %s", (mode, order_id))
            conn.commit()
            return jsonify({"message": f"Order #{order_id} paid via {mode}"}), 200
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)