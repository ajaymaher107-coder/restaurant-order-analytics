from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from database import get_db_connection


def init_db():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS category (
                    cat_id INT AUTO_INCREMENT PRIMARY KEY,
                    cname VARCHAR(50) NOT NULL UNIQUE
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sub_category (
                    scid INT AUTO_INCREMENT PRIMARY KEY,
                    cat_id INT NOT NULL,
                    name VARCHAR(50) NOT NULL,
                    FOREIGN KEY (cat_id) REFERENCES category(cat_id) ON DELETE CASCADE
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS menu (
                    mid INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    scid INT NOT NULL,
                    price DECIMAL(10, 2) NOT NULL,
                    is_available BOOLEAN DEFAULT TRUE,
                    FOREIGN KEY (scid) REFERENCES sub_category(scid) ON DELETE CASCADE
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS customer (
                    cid INT AUTO_INCREMENT PRIMARY KEY,
                    cname VARCHAR(100) NOT NULL,
                    ph VARCHAR(15) NOT NULL UNIQUE,
                    email VARCHAR(100)
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    order_id INT AUTO_INCREMENT PRIMARY KEY,
                    order_dt DATETIME DEFAULT CURRENT_TIMESTAMP,
                    cid INT NOT NULL,
                    amt DECIMAL(10, 2) DEFAULT 0.00,
                    payment_method VARCHAR(30) DEFAULT 'Pending',
                    order_status VARCHAR(30) DEFAULT 'Unpaid',
                    FOREIGN KEY (cid) REFERENCES customer(cid) ON DELETE CASCADE
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS order_item (
                    oid INT AUTO_INCREMENT PRIMARY KEY,
                    mid INT NOT NULL,
                    qty INT NOT NULL,
                    order_id INT NOT NULL,
                    FOREIGN KEY (mid) REFERENCES menu(mid),
                    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
                )
            """)
        conn.commit()
    finally:
        conn.close()


def get_all_categories() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM category ORDER BY cat_id")
            return cursor.fetchall()
    finally:
        conn.close()


def get_all_sub_categories() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT sc.scid, sc.cat_id, sc.name, c.cname AS category_name
                FROM sub_category sc
                JOIN category c ON sc.cat_id = c.cat_id
                ORDER BY sc.scid
            """)
            return cursor.fetchall()
    finally:
        conn.close()


def get_food_menu(scid: Optional[int] = None, include_unavailable: bool = False) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = """
                SELECT m.mid, m.name, m.scid, sc.name AS sub_category,
                       c.cname AS category, m.price, m.is_available
                FROM menu m
                JOIN sub_category sc ON m.scid = sc.scid
                JOIN category c ON sc.cat_id = c.cat_id
                WHERE 1=1
            """
            params = []
            if not include_unavailable:
                sql += " AND m.is_available = TRUE"
            if scid:
                sql += " AND m.scid = %s"
                params.append(scid)

            sql += " ORDER BY m.mid"
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
            for r in rows:
                r["price"] = float(r["price"])
                r["is_available"] = bool(r["is_available"])
            return rows
    finally:
        conn.close()


def add_food_item(name: str, scid: int, price: float, is_available: bool = True) -> Dict[str, Any]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT scid FROM sub_category WHERE scid = %s", (scid,))
            if not cursor.fetchone():
                raise ValueError(f"Sub-category ID {scid} does not exist")

            cursor.execute(
                "INSERT INTO menu (name, scid, price, is_available) VALUES (%s, %s, %s, %s)",
                (name.strip(), scid, price, is_available)
            )
            conn.commit()
            return {
                "mid": cursor.lastrowid,
                "name": name.strip(),
                "scid": scid,
                "price": float(price),
                "is_available": is_available
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_food_item(
    mid: int,
    name: Optional[str] = None,
    scid: Optional[int] = None,
    price: Optional[float] = None,
    is_available: Optional[bool] = None
) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM menu WHERE mid = %s", (mid,))
            existing = cursor.fetchone()
            if not existing:
                return None

            new_name = name.strip() if name is not None else existing["name"]
            new_scid = scid if scid is not None else existing["scid"]
            new_price = float(price) if price is not None else float(existing["price"])
            new_avail = is_available if is_available is not None else bool(existing["is_available"])

            cursor.execute(
                "UPDATE menu SET name = %s, scid = %s, price = %s, is_available = %s WHERE mid = %s",
                (new_name, new_scid, new_price, new_avail, mid)
            )
            conn.commit()
            return {
                "mid": mid,
                "name": new_name,
                "scid": new_scid,
                "price": new_price,
                "is_available": new_avail
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_food_item(mid: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT name FROM menu WHERE mid = %s", (mid,))
            dish = cursor.fetchone()
            if not dish:
                return None

            # Protect historical orders if dish has been ordered before
            cursor.execute("SELECT COUNT(*) AS cnt FROM order_item WHERE mid = %s", (mid,))
            used_count = cursor.fetchone()["cnt"]

            if used_count > 0:
                cursor.execute("UPDATE menu SET is_available = FALSE WHERE mid = %s", (mid,))
                conn.commit()
                return {
                    "mid": mid,
                    "soft_deleted": True,
                    "message": f"'{dish['name']}' is linked to {used_count} past order(s); marked unavailable instead of hard deleting."
                }

            cursor.execute("DELETE FROM menu WHERE mid = %s", (mid,))
            conn.commit()
            return {
                "mid": mid,
                "soft_deleted": False,
                "message": f"'{dish['name']}' permanently deleted from menu."
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_customers() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM customer ORDER BY cid")
            return cursor.fetchall()
    finally:
        conn.close()


def create_customer(cname: str, ph: str, email: Optional[str] = None) -> Dict[str, Any]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT cid FROM customer WHERE ph = %s", (ph.strip(),))
            if cursor.fetchone():
                raise ValueError("Phone number already registered")

            cursor.execute(
                "INSERT INTO customer (cname, ph, email) VALUES (%s, %s, %s)",
                (cname.strip(), ph.strip(), email)
            )
            conn.commit()
            return {
                "cid": cursor.lastrowid,
                "cname": cname.strip(),
                "ph": ph.strip(),
                "email": email
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def place_new_order(cid: int, payment_method: str, items: List[Dict[str, int]]) -> Dict[str, Any]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT cid FROM customer WHERE cid = %s", (cid,))
            if not cursor.fetchone():
                raise LookupError(f"Customer ID #{cid} not found")

            if not items:
                raise ValueError("Order must include at least one item")

            order_status = "Unpaid" if payment_method == "Pending" else "Paid"
            now_dt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            cursor.execute(
                "INSERT INTO orders (order_dt, cid, amt, payment_method, order_status) VALUES (%s, %s, %s, %s, %s)",
                (now_dt, cid, 0.0, payment_method, order_status)
            )
            new_order_id = cursor.lastrowid

            total_amount = 0.0
            order_lines = []

            for item in items:
                mid = item["mid"]
                qty = item["qty"]
                if qty <= 0:
                    raise ValueError(f"Quantity must be positive for dish ID #{mid}")

                cursor.execute("SELECT name, price, is_available FROM menu WHERE mid = %s", (mid,))
                dish = cursor.fetchone()
                if not dish or not dish["is_available"]:
                    raise ValueError(f"Menu item ID #{mid} is unavailable or invalid")

                unit_price = float(dish["price"])
                subtotal = round(unit_price * qty, 2)
                total_amount += subtotal

                cursor.execute(
                    "INSERT INTO order_item (mid, qty, order_id) VALUES (%s, %s, %s)",
                    (mid, qty, new_order_id)
                )
                order_lines.append({
                    "oid": cursor.lastrowid,
                    "mid": mid,
                    "dish_name": dish["name"],
                    "qty": qty,
                    "unit_price": unit_price,
                    "subtotal": subtotal
                })

            total_amount = round(total_amount, 2)
            cursor.execute("UPDATE orders SET amt = %s WHERE order_id = %s", (total_amount, new_order_id))
            conn.commit()

            return {
                "order_id": new_order_id,
                "order_dt": now_dt,
                "cid": cid,
                "amt": total_amount,
                "payment_method": payment_method,
                "order_status": order_status,
                "items": order_lines
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_orders_list(status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = """
                SELECT o.order_id, o.order_dt, o.cid, c.cname, c.ph,
                       o.amt, o.payment_method, o.order_status
                FROM orders o
                JOIN customer c ON o.cid = c.cid
            """
            params = []
            if status:
                sql += " WHERE o.order_status = %s"
                params.append(status)

            sql += " ORDER BY o.order_id DESC LIMIT %s"
            params.append(limit)

            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()
            for r in rows:
                r["order_dt"] = str(r["order_dt"])
                r["amt"] = float(r["amt"])
            return rows
    finally:
        conn.close()


def get_order_bill_details(order_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT o.order_id, o.order_dt, o.cid, c.cname, c.ph, c.email,
                       o.amt, o.payment_method, o.order_status
                FROM orders o
                JOIN customer c ON o.cid = c.cid
                WHERE o.order_id = %s
            """, (order_id,))
            order = cursor.fetchone()
            if not order:
                return None

            cursor.execute("""
                SELECT oi.oid, oi.mid, m.name AS dish_name, oi.qty,
                       m.price AS unit_price, (oi.qty * m.price) AS subtotal
                FROM order_item oi
                JOIN menu m ON oi.mid = m.mid
                WHERE oi.order_id = %s
            """, (order_id,))
            items = cursor.fetchall()
            for it in items:
                it["unit_price"] = float(it["unit_price"])
                it["subtotal"] = float(it["subtotal"])

            order["order_dt"] = str(order["order_dt"])
            order["amt"] = float(order["amt"])
            order["items"] = items
            return order
    finally:
        conn.close()


def process_order_payment(order_id: int, payment_method: str) -> Optional[Dict[str, Any]]:
    if payment_method not in ("UPI", "Cash", "Card"):
        raise ValueError("payment_method must be 'UPI', 'Cash', or 'Card'")

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT order_id, amt FROM orders WHERE order_id = %s", (order_id,))
            order = cursor.fetchone()
            if not order:
                return None

            cursor.execute(
                "UPDATE orders SET payment_method = %s, order_status = 'Paid' WHERE order_id = %s",
                (payment_method, order_id)
            )
            conn.commit()
            return {
                "order_id": order_id,
                "amount_paid": float(order["amt"]),
                "payment_method": payment_method,
                "order_status": "Paid"
            }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_sales_forecast_sql() -> Dict[str, Any]:
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                WITH daily_sales AS (
                    SELECT
                        DATE(order_dt) AS sale_day,
                        DAYNAME(DATE(order_dt)) AS day_name,
                        ROUND(SUM(amt), 2) AS actual_sale
                    FROM orders
                    WHERE order_dt >= DATE_SUB(CURDATE(), INTERVAL 21 DAY)
                    GROUP BY DATE(order_dt)
                ),
                window_metrics AS (
                    SELECT
                        sale_day,
                        day_name,
                        actual_sale,
                        LAG(actual_sale, 1) OVER (ORDER BY sale_day) AS prev_day_sale,
                        LAG(actual_sale, 7) OVER (ORDER BY sale_day) AS last_week_same_day,
                        LEAD(actual_sale, 1) OVER (ORDER BY sale_day) AS next_day_actual,
                        ROUND(
                            AVG(actual_sale) OVER (
                                ORDER BY sale_day
                                ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
                            ), 2
                        ) AS moving_avg_7d
                    FROM daily_sales
                )
                SELECT
                    sale_day,
                    day_name,
                    actual_sale,
                    COALESCE(prev_day_sale, actual_sale) AS prev_day_sale,
                    COALESCE(last_week_same_day, moving_avg_7d) AS last_week_same_day,
                    next_day_actual,
                    moving_avg_7d,
                    ROUND(
                        (0.50 * COALESCE(last_week_same_day, moving_avg_7d)) +
                        (0.30 * moving_avg_7d) +
                        (0.20 * actual_sale),
                        2
                    ) AS predicted_next_day
                FROM window_metrics
                ORDER BY sale_day ASC
            """)
            rows = cursor.fetchall()

        if not rows:
            return {
                "tomorrow_predicted": 0.0,
                "next_7_days_total": 0.0,
                "wow_growth_pct": 0.0,
                "chart_labels": [],
                "actual_series": [],
                "predicted_series": [],
                "table_rows": []
            }

        for r in rows:
            r["sale_day_str"] = str(r["sale_day"])
            r["actual_sale"] = float(r["actual_sale"])
            r["prev_day_sale"] = float(r["prev_day_sale"])
            r["last_week_same_day"] = float(r["last_week_same_day"])
            r["next_day_actual"] = float(r["next_day_actual"]) if r["next_day_actual"] is not None else None
            r["moving_avg_7d"] = float(r["moving_avg_7d"])
            r["predicted_next_day"] = float(r["predicted_next_day"])

        recent_7 = rows[-7:]
        recent_7_sum = sum(r["actual_sale"] for r in recent_7)
        prev_7_sum = sum(r["last_week_same_day"] for r in recent_7)
        raw_wow = ((recent_7_sum - prev_7_sum) / prev_7_sum * 100) if prev_7_sum > 0 else 0.0
        wow_growth_pct = round(raw_wow, 1)
        growth_factor = max(-0.20, min(0.20, raw_wow / 100.0)) * 0.5

        tomorrow_predicted = rows[-1]["predicted_next_day"]
        last_date = rows[-1]["sale_day"]
        latest_ma7 = rows[-1]["moving_avg_7d"]

        future_labels = []
        future_values = []
        for step in range(1, 8):
            future_dt = last_date + timedelta(days=step)
            future_labels.append(f"{future_dt} (Est.)")
            if step == 1:
                future_values.append(tomorrow_predicted)
            else:
                ref_idx = -7 + ((step - 1) % len(recent_7))
                weekday_base = recent_7[ref_idx]["actual_sale"]
                proj = round(((0.65 * weekday_base) + (0.35 * latest_ma7)) * (1 + growth_factor), 2)
                future_values.append(proj)

        hist_14 = rows[-14:]
        chart_labels = [r["sale_day_str"] for r in hist_14] + future_labels
        actual_series = [r["actual_sale"] for r in hist_14] + [None] * 7
        backtest_preds = [hist_14[0]["moving_avg_7d"]] + [r["predicted_next_day"] for r in hist_14[:-1]]
        predicted_series = backtest_preds + future_values

        table_rows = []
        for r in reversed(rows[-7:]):
            table_rows.append({
                "sale_day": r["sale_day_str"],
                "day_name": r["day_name"],
                "actual_sale": r["actual_sale"],
                "prev_day_sale": r["prev_day_sale"],
                "last_week_same_day": r["last_week_same_day"],
                "next_day_actual": r["next_day_actual"],
                "predicted_next_day": r["predicted_next_day"]
            })

        return {
            "tomorrow_predicted": tomorrow_predicted,
            "next_7_days_total": round(sum(future_values), 2),
            "wow_growth_pct": wow_growth_pct,
            "chart_labels": chart_labels,
            "actual_series": actual_series,
            "predicted_series": predicted_series,
            "table_rows": table_rows
        }
    finally:
        conn.close()


def get_owner_dashboard_metrics(
    period: str = "1m",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> Dict[str, Any]:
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

            # Last 7 Days Daily Graph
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

            # Historical Date Range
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

            # Period KPIs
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

        forecast = get_sales_forecast_sql()

        return {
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
            "payment_split": {r["payment_method"]: float(r["total"]) for r in pay_rows},
            "predictive_forecast": forecast
        }
    finally:
        conn.close()