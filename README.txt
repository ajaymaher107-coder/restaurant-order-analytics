Author - Ajay V. Maher
Date of creation - 03/10/2026

# Restaurant Billing & Owner Sales Analytics System

A full-stack Restaurant Order Management and Business Analytics application built with **MySQL**, **Python (PyMySQL)**, **FastAPI**, and **Flask**.

## Features
- **POS Order & Billing Portal (Flask + Bootstrap):** Filter menu items by sub-category, register new customers, create multi-item orders, and generate itemized printable receipts.
- **RESTful Backend API (FastAPI + Pure SQL):** Modular endpoints powered by parameterized SQL queries (`JOIN`, `GROUP BY`, `SUM`, `COALESCE`) without ORM overhead.
- **Owner Analytics Dashboard (Chart.js):**
  - **Last 7 Days Sales Trend** line chart and **Today's Live Sale** counter.
  - **Historical & Custom Date Explorer** (`Last Month`, `6 Months`, `1 Year`, and custom date ranges).
  - **Business KPIs:** Most selling dish, Top 5 bestsellers, Average Order Value (AOV), Category-wise revenue breakdown, and Payment Mode split (UPI, Cash, Card).
- **Automated Data Seeding:** CSV loaders for master tables and a 365-day historical order generator.

## Tech Stack
- **Database:** MySQL
- **Backend:** Python, FastAPI, Uvicorn, PyMySQL, Pydantic
- **Frontend:** Flask, Jinja2, Bootstrap 5, Chart.js

## Setup & Installation

1. **Clone the repository**
   ```bash
   git clone [https://github.com/YOUR_USERNAME/restaurant-order-analytics.git](https://github.com/YOUR_USERNAME/restaurant-order-analytics.git)
   cd restaurant-order-analytics