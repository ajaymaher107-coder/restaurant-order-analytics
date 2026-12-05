from fastapi import FastAPI, HTTPException
from typing import Optional
import models
import schemas

models.init_db()

app = FastAPI(
    title="Restaurant Management System",
    description="Restaurant Management System"
)


@app.get("/categories")
def get_categories():
    return models.get_all_categories()


@app.get("/sub_categories")
def get_sub_categories():
    return models.get_all_sub_categories()


@app.get("/menu")
def display_food_menu(scid: Optional[int] = None, include_unavailable: bool = False):
    return models.get_food_menu(scid=scid, include_unavailable=include_unavailable)


@app.post("/menu", status_code=201)
def add_food(food: schemas.FoodCreate):
    try:
        return models.add_food_item(
            name=food.name,
            scid=food.scid,
            price=food.price,
            is_available=food.is_available
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/menu/{mid}")
def update_food(mid: int, food: schemas.FoodUpdate):
    updated = models.update_food_item(
        mid=mid,
        name=food.name,
        scid=food.scid,
        price=food.price,
        is_available=food.is_available
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Food item #{mid} not found")
    return updated


@app.delete("/menu/{mid}")
def delete_food(mid: int):
    result = models.delete_food_item(mid)
    if not result:
        raise HTTPException(status_code=404, detail=f"Food item #{mid} not found")
    return result


@app.get("/customers")
def get_customers():
    return models.get_all_customers()


@app.post("/customers", status_code=201)
def register_customer(customer: schemas.CustomerCreate):
    try:
        return models.create_customer(cname=customer.cname, ph=customer.ph, email=customer.email)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/orders", status_code=201)
def place_order(order_req: schemas.OrderCreate):
    try:
        items_data = [{"mid": it.mid, "qty": it.qty} for it in order_req.items]
        return models.place_new_order(
            cid=order_req.cid,
            payment_method=order_req.payment_method,
            items=items_data
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/orders")
def view_orders(status: Optional[str] = None, limit: int = 50):
    return models.get_orders_list(status=status, limit=limit)


@app.get("/orders/{order_id}")
@app.get("/orders/{order_id}/bill")
def print_bill(order_id: int):
    bill = models.get_order_bill_details(order_id)
    if not bill:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found")
    return bill


@app.put("/orders/{order_id}/pay")
def process_payment(order_id: int, payment: schemas.PaymentProcess):
    try:
        result = models.process_order_payment(order_id=order_id, payment_method=payment.payment_method)
        if not result:
            raise HTTPException(status_code=404, detail=f"Order #{order_id} not found")
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/analytics/owner-dashboard")
def get_owner_dashboard(
    period: str = "1m",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    return models.get_owner_dashboard_metrics(period=period, start_date=start_date, end_date=end_date)


@app.get("/analytics/sales-forecast")
def get_predictive_sales():
    return models.get_sales_forecast_sql()