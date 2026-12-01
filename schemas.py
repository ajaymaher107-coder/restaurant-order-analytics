from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

# --- Menu Schemas ---
class MenuResponse(BaseModel):
    mid: int
    name: str
    scid: int
    price: float
    is_available: bool

    class Config:
        from_attributes = True

# --- Customer Schemas ---
class CustomerCreate(BaseModel):
    cname: str
    ph: str
    email: Optional[str] = None

class CustomerResponse(CustomerCreate):
    cid: int

    class Config:
        from_attributes = True

# --- Order Schemas ---
class OrderItemCreate(BaseModel):
    mid: int
    qty: int

class OrderCreate(BaseModel):
    cid: int
    payment_method: str = "UPI"
    items: List[OrderItemCreate]

class OrderItemDetail(BaseModel):
    oid: int
    mid: int
    qty: int

    class Config:
        from_attributes = True

class OrderResponse(BaseModel):
    order_id: int
    order_dt: datetime
    cid: int
    amt: float
    payment_method: str
    order_status: str
    items: List[OrderItemDetail]

    class Config:
        from_attributes = True