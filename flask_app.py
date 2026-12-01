from flask import Flask, render_template, request, redirect, url_for, flash
import requests

app = Flask(__name__)
app.secret_key = "restaurant_secret_key"

# Base URL where your FastAPI server is running
FASTAPI_URL = "http://127.0.0.1:8000"

# 1. Home Page: View Menu, Filter by Sub-Category, and Place Order
@app.route("/")
def index():
    scid = request.args.get("scid")
    
    # Fetch sub-categories and customers from FastAPI
    sub_categories = requests.get(f"{FASTAPI_URL}/sub_categories").json()
    customers = requests.get(f"{FASTAPI_URL}/customers").json()
    
    # Fetch menu items (filtered if scid is selected)
    menu_params = {"scid": scid} if scid else {}
    menu_items = requests.get(f"{FASTAPI_URL}/menu", params=menu_params).json()
    
    return render_template(
        "index.html",
        menu_items=menu_items,
        sub_categories=sub_categories,
        customers=customers,
        selected_scid=int(scid) if scid else None
    )

# 2. Register New Customer via Form
@app.route("/add_customer", methods=["POST"])
def add_customer():
    payload = {
        "cname": request.form.get("cname"),
        "ph": request.form.get("ph"),
        "email": request.form.get("email")
    }
    response = requests.post(f"{FASTAPI_URL}/customers", json=payload)
    
    if response.status_code == 200:
        flash("Customer registered successfully!", "success")
    else:
        error_msg = response.json().get("detail", "Error adding customer")
        flash(f"Failed: {error_msg}", "danger")
        
    return redirect(url_for("index"))

# 3. Submit Order Form to FastAPI
@app.route("/place_order", methods=["POST"])
def place_order():
    cid = int(request.form.get("cid"))
    payment_method = request.form.get("payment_method")
    
    # Collect all menu items where quantity > 0
    items = []
    for key, value in request.form.items():
        if key.startswith("qty_") and value:
            qty = int(value)
            if qty > 0:
                mid = int(key.split("_")[1])
                items.append({"mid": mid, "qty": qty})
                
    if not items:
        flash("Please select at least 1 dish quantity to place an order!", "warning")
        return redirect(url_for("index"))

    order_payload = {
        "cid": cid,
        "payment_method": payment_method,
        "items": items
    }
    
    response = requests.post(f"{FASTAPI_URL}/orders", json=order_payload)
    
    if response.status_code == 200:
        order_data = response.json()
        return redirect(url_for("view_receipt", order_id=order_data["order_id"]))
    else:
        error_msg = response.json().get("detail", "Could not place order")
        flash(f"Order Failed: {error_msg}", "danger")
        return redirect(url_for("index"))

# 4. View Order Bill / Receipt
@app.route("/receipt/<int:order_id>")
def view_receipt(order_id):
    order_res = requests.get(f"{FASTAPI_URL}/orders/{order_id}")
    if order_res.status_code != 200:
        flash("Order not found!", "danger")
        return redirect(url_for("index"))
        
    order = order_res.json()
    
    # Fetch menu & customers to map IDs to actual names on the bill
    menu_list = requests.get(f"{FASTAPI_URL}/menu").json()
    menu_map = {item["mid"]: item for item in menu_list}
    
    customers = requests.get(f"{FASTAPI_URL}/customers").json()
    customer_map = {c["cid"]: c for c in customers}
    
    return render_template(
        "receipt.html",
        order=order,
        menu_map=menu_map,
        customer=customer_map.get(order["cid"], {})
    )
@app.route("/dashboard")
def dashboard():
    period = request.args.get("period", "1m")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")

    params = {"period": period}
    if period == "custom" and start_date and end_date:
        params["start_date"] = start_date
        params["end_date"] = end_date

    data = requests.get(f"{FASTAPI_URL}/analytics/owner-dashboard", params=params).json()

    return render_template(
        "dashboard.html",
        data=data,
        period=period,
        start_date=start_date,
        end_date=end_date
    )

if __name__ == "__main__":
    app.run(port=5000, debug=True)