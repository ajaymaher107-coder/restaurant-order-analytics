from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from sqlalchemy import func, desc
from datetime import datetime, timedelta
from typing import List, Optional

import models
import schemas
from database import engine, get_db

models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Restaurant Billing & Order API",
    description="Mini project built with FastAPI, Python, and MySQL"
)

# 1. Get all categories
@app.get("/categories")
def get_categories(db: Session = Depends(get_db)):
    return db.query(models.Category).all()

# 2. Get full menu or filter by sub-category ID (scid)
@app.get("/menu", response_model=List[schemas.MenuResponse])
def get_menu(scid: int = None, db: Session = Depends(get_db)):
    query = db.query(models.Menu).filter(models.Menu.is_available == True)
    if scid:
        query = query.filter(models.Menu.scid == scid)
    return query.all()

# 3. Register a new Customer
@app.post("/customers", response_model=schemas.CustomerResponse)
def create_customer(customer: schemas.CustomerCreate, db: Session = Depends(get_db)):
    existing = db.query(models.Customer).filter(models.Customer.ph == customer.ph).first()
    if existing:
        raise HTTPException(status_code=400, detail="Phone number already registered")
    
    new_cust = models.Customer(cname=customer.cname, ph=customer.ph, email=customer.email)
    db.add(new_cust)
    db.commit()
    db.refresh(new_cust)
    return new_cust

# 4. Place a New Order (Auto-calculates total bill amount)
@app.post("/orders", response_model=schemas.OrderResponse)
def create_order(order_req: schemas.OrderCreate, db: Session = Depends(get_db)):
    # Verify customer exists
    customer = db.query(models.Customer).filter(models.Customer.cid == order_req.cid).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer ID not found")

    # Create order entry first
    new_order = models.Order(cid=order_req.cid, payment_method=order_req.payment_method, amt=0.0)
    db.add(new_order)
    db.flush()  # Generates new_order.order_id before committing

    total_amount = 0.0

    # Process each ordered item
    for item in order_req.items:
        menu_item = db.query(models.Menu).filter(models.Menu.mid == item.mid).first()
        if not menu_item or not menu_item.is_available:
            db.rollback()
            raise HTTPException(status_code=400, detail=f"Menu item ID {item.mid} is unavailable or invalid")
        
        line_total = float(menu_item.price) * item.qty
        total_amount += line_total

        order_item = models.OrderItem(
            mid=item.mid,
            qty=item.qty,
            order_id=new_order.order_id
        )
        db.add(order_item)

    # Update final order amount
    new_order.amt = total_amount
    db.commit()
    db.refresh(new_order)
    return new_order

# 5. Get Order Details by ID
@app.get("/orders/{order_id}", response_model=schemas.OrderResponse)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

# Add these two routes inside your existing main.py:

@app.get("/sub_categories")
def get_sub_categories(db: Session = Depends(get_db)):
    return db.query(models.SubCategory).all()

@app.get("/customers", response_model=List[schemas.CustomerResponse])
def get_all_customers(db: Session = Depends(get_db)):
    return db.query(models.Customer).all()
@app.get("/analytics/owner-dashboard")
def get_owner_dashboard(
    period: str = "1m",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    now = datetime.now()
    today_start = datetime(now.year, now.month, now.day)

    # 1. TODAY'S SALE & TODAY'S ORDERS
    today_stats = db.query(
        func.coalesce(func.sum(models.Order.amt), 0),
        func.count(models.Order.order_id)
    ).filter(models.Order.order_dt >= today_start).first()

    # 2. LAST 7 DAYS DAY-BY-DAY GRAPH (Fixed Top Graph from your sketch)
    seven_days_ago = today_start - timedelta(days=7)
    last_7d_rows = (
        db.query(
            func.date(models.Order.order_dt).label("day"),
            func.sum(models.Order.amt).label("total")
        )
        .filter(models.Order.order_dt >= seven_days_ago)
        .group_by(func.date(models.Order.order_dt))
        .order_by("day")
        .all()
    )
    last_7d_labels = [str(r.day) for r in last_7d_rows]
    last_7d_values = [float(r.total) for r in last_7d_rows]

    # 3. TOTAL MENU ITEMS COUNT
    total_menu_items = db.query(func.count(models.Menu.mid)).scalar()
    active_menu_items = db.query(func.count(models.Menu.mid)).filter(models.Menu.is_available == True).scalar()

    # 4. DETERMINE BOTTOM FILTER DATE RANGE (Last Month, 6M, 1Yr, or Custom)
    if period == "custom" and start_date and end_date:
        filter_start = datetime.strptime(start_date, "%Y-%m-%d")
        filter_end = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        period_label = f"Custom ({start_date} to {end_date})"
    elif period == "6m":
        filter_start = now - timedelta(days=180)
        filter_end = now + timedelta(days=1)
        period_label = "Last 6 Months"
    elif period == "1y":
        filter_start = now - timedelta(days=365)
        filter_end = now + timedelta(days=1)
        period_label = "Last 1 Year"
    else:  # Default: Last Month ('1m')
        filter_start = now - timedelta(days=30)
        filter_end = now + timedelta(days=1)
        period_label = "Last Month (30 Days)"

    # 5. MOST SELLING DISH & TOP 5 DISHES
    top_dishes_query = (
        db.query(
            models.Menu.name,
            func.sum(models.OrderItem.qty).label("qty_sold"),
            func.sum(models.OrderItem.qty * models.Menu.price).label("revenue")
        )
        .join(models.OrderItem, models.Menu.mid == models.OrderItem.mid)
        .join(models.Order, models.Order.order_id == models.OrderItem.order_id)
        .filter(models.Order.order_dt >= filter_start, models.Order.order_dt < filter_end)
        .group_by(models.Menu.mid, models.Menu.name)
        .order_by(desc("qty_sold"))
        .limit(5)
        .all()
    )
    most_selling_dish = top_dishes_query[0].name if top_dishes_query else "N/A"
    most_selling_qty = int(top_dishes_query[0].qty_sold) if top_dishes_query else 0

    top_5_dishes = [
        {"name": r.name, "qty": int(r.qty_sold), "revenue": float(r.revenue)}
        for r in top_dishes_query
    ]

    # 6. BOTTOM FILTERED PERIOD KPIs (Total Sale, Orders, Avg Order Value)
    period_kpis = db.query(
        func.coalesce(func.sum(models.Order.amt), 0),
        func.count(models.Order.order_id),
        func.coalesce(func.avg(models.Order.amt), 0)
    ).filter(
        models.Order.order_dt >= filter_start,
        models.Order.order_dt < filter_end
    ).first()

    # 7. CATEGORY-WISE REVENUE (Owner Insight: Which food category makes the most money?)
    cat_rows = (
        db.query(
            models.Category.cname,
            func.sum(models.OrderItem.qty * models.Menu.price).label("cat_rev")
        )
        .join(models.SubCategory, models.Category.cat_id == models.SubCategory.cat_id)
        .join(models.Menu, models.SubCategory.scid == models.Menu.scid)
        .join(models.OrderItem, models.Menu.mid == models.OrderItem.mid)
        .join(models.Order, models.Order.order_id == models.OrderItem.order_id)
        .filter(models.Order.order_dt >= filter_start, models.Order.order_dt < filter_end)
        .group_by(models.Category.cat_id, models.Category.cname)
        .order_by(desc("cat_rev"))
        .all()
    )

    # 8. PAYMENT MODE SPLIT (UPI vs Cash vs Card)
    pay_rows = (
        db.query(
            models.Order.payment_method,
            func.sum(models.Order.amt).label("total")
        )
        .filter(models.Order.order_dt >= filter_start, models.Order.order_dt < filter_end)
        .group_by(models.Order.payment_method)
        .all()
    )

    return {
        "today_sale": float(today_stats[0]),
        "today_orders": int(today_stats[1]),
        "last_7d_labels": last_7d_labels,
        "last_7d_values": last_7d_values,
        "total_menu_items": total_menu_items,
        "active_menu_items": active_menu_items,
        "most_selling_dish": most_selling_dish,
        "most_selling_qty": most_selling_qty,
        "period_label": period_label,
        "period_sale": float(period_kpis[0]),
        "period_orders": int(period_kpis[1]),
        "avg_order_value": float(period_kpis[2]),
        "top_5_dishes": top_5_dishes,
        "category_sales": {r.cname: float(r.cat_rev) for r in cat_rows},
        "payment_split": {r.payment_method: float(r.total) for r in pay_rows}
    }