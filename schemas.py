from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class MenuResponse(BaseModel):
    mid: int
    name: str
    scid: int
    price: float
    is_available: bool

    class Config:
        from_attributes = True

class CustomerCreate(BaseModel):
    cname: str
    ph: str
    email: Optional[str] = None

class CustomerResponse(CustomerCreate):
    cid: int

    class Config:
        from_attributes = True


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

class FoodCreate(BaseModel):
    name: str
    scid: int
    price: float
    is_available: bool = True

class FoodUpdate(BaseModel):
    name: Optional[str] = None
    scid: Optional[int] = None
    price: Optional[float] = None
    is_available: Optional[bool] = None

class CustomerCreate(BaseModel):
    cname: str
    ph: str
    email: Optional[str] = None

class OrderItemCreate(BaseModel):
    mid: int
    qty: int

class OrderCreate(BaseModel):
    cid: int
    payment_method: str = "Pending"  
    items: List[OrderItemCreate]

class PaymentProcess(BaseModel):
    payment_method: str