from sqlalchemy import Column, Integer, String, DECIMAL, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from database import Base

class Category(Base):
    __tablename__ = "category"
    cat_id = Column(Integer, primary_key=True, index=True)
    cname = Column(String(50), unique=True, nullable=False)
    sub_categories = relationship("SubCategory", back_populates="category")

class SubCategory(Base):
    __tablename__ = "sub_category"
    scid = Column(Integer, primary_key=True, index=True)
    cat_id = Column(Integer, ForeignKey("category.cat_id"), nullable=False)
    name = Column(String(50), nullable=False)
    category = relationship("Category", back_populates="sub_categories")
    menu_items = relationship("Menu", back_populates="sub_category")

class Menu(Base):
    __tablename__ = "menu"
    mid = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    scid = Column(Integer, ForeignKey("sub_category.scid"), nullable=False)
    price = Column(DECIMAL(10, 2), nullable=False)
    is_available = Column(Boolean, default=True)
    sub_category = relationship("SubCategory", back_populates="menu_items")

class Customer(Base):
    __tablename__ = "customer"
    cid = Column(Integer, primary_key=True, index=True)
    cname = Column(String(100), nullable=False)
    ph = Column(String(15), unique=True, nullable=False)
    email = Column(String(100), nullable=True)
    orders = relationship("Order", back_populates="customer")

class Order(Base):
    __tablename__ = "orders"
    order_id = Column(Integer, primary_key=True, index=True)
    order_dt = Column(DateTime, default=datetime.now)
    cid = Column(Integer, ForeignKey("customer.cid"), nullable=False)
    amt = Column(DECIMAL(10, 2), default=0.00)
    payment_method = Column(String(30), default="UPI")
    order_status = Column(String(30), default="Completed")
    
    customer = relationship("Customer", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")

class OrderItem(Base):
    __tablename__ = "order_item"
    oid = Column(Integer, primary_key=True, index=True)
    mid = Column(Integer, ForeignKey("menu.mid"), nullable=False)
    qty = Column(Integer, nullable=False)
    order_id = Column(Integer, ForeignKey("orders.order_id"), nullable=False)
    
    order = relationship("Order", back_populates="items")
    menu_item = relationship("Menu")