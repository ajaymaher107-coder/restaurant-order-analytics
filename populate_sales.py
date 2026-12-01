import random
from datetime import datetime, timedelta
from database import SessionLocal, engine
import models

# Ensure all tables exist
models.Base.metadata.create_all(bind=engine)

def generate_one_year_sales():
    db = SessionLocal()
    try:
        # 1. Verify Master Data (Menu & Customers) exists first
        menu_items = db.query(models.Menu).filter(models.Menu.is_available == True).all()
        customers = db.query(models.Customer).all()

        if not menu_items or not customers:
            print("Menu or Customers table is empty! Running seed_data.py first...")
            import seed_data
            seed_data.seed_master_data()
            menu_items = db.query(models.Menu).filter(models.Menu.is_available == True).all()
            customers = db.query(models.Customer).all()

        # Map menu IDs to prices for fast lookup
        price_map = {m.mid: float(m.price) for m in menu_items}
        customer_ids = [c.cid for c in customers]

        # Group dish IDs by type for realistic restaurant ordering
        paneer_dishes = [16, 17, 18, 19, 20]          # mid 16 = Paneer Butter Masala
        veg_mains = [21, 22, 23, 24, 25, 26]
        non_veg_mains = [39, 40, 41, 42, 43, 44, 45]  # mid 39 = Butter Chicken
        breads = [54, 55, 56, 57, 58, 59, 60, 61]     # Rotis & Naans
        starters_soups = [1, 2, 6, 7, 8, 11, 12, 27, 30, 31, 32, 34]
        biryanis_rice = [62, 63, 64, 65, 66, 67, 68]
        desserts_drinks = [48, 49, 51, 52, 53, 69, 70, 71, 72, 73]

        # 2. Clear existing orders to avoid duplicate/messy graph data
        print("Clearing old test orders from 'order_item' and 'orders'...")
        db.query(models.OrderItem).delete()
        db.query(models.Order).delete()
        db.commit()

        now = datetime.now()
        payment_modes = ["UPI", "Cash", "Card"]
        payment_weights = [65, 20, 15]  # 65% UPI, 20% Cash, 15% Card

        # Exact targets from your notebook for Today (0) & Last 7 Days (1 to 7 days ago)
        # 7 days ago -> 1 day ago: 12k, 9k, 13k, 13k, 18k, 12.5k, 8k | Today: 7.6k
        exact_targets = {
            0: 7600,   # Today = 7.6k
            1: 8000,   # Yesterday = 8k
            2: 12500,  # 2 days ago = 12.5k
            3: 18000,  # 3 days ago = 18k
            4: 13000,  # 4 days ago = 13k
            5: 13000,  # 5 days ago = 13k
            6: 9000,   # 6 days ago = 9k
            7: 12000   # 7 days ago = 12k
        }

        total_orders_created = 0
        total_items_created = 0
        grand_revenue = 0.0

        print("Generating 365 days of realistic restaurant orders...")

        # Loop from 365 days ago down to Today (0)
        for days_ago in range(365, -1, -1):
            target_date = now - timedelta(days=days_ago)

            # Determine daily revenue target
            if days_ago in exact_targets:
                daily_target = exact_targets[days_ago]
            else:
                # Weekends (Friday=4, Saturday=5, Sunday=6) have higher sales (11k - 19k)
                if target_date.weekday() in (4, 5, 6):
                    daily_target = random.randint(11500, 19000)
                else:
                    # Weekdays have moderate sales (6.5k - 13.5k)
                    daily_target = random.randint(6500, 13500)

            day_revenue = 0.0

            while day_revenue < daily_target:
                # Pick lunch (12 PM - 3 PM) or dinner (7 PM - 11 PM) timestamp
                hour = random.choice([12, 13, 14, 15, 19, 20, 21, 22])
                order_dt = target_date.replace(
                    hour=hour,
                    minute=random.randint(0, 59),
                    second=random.randint(0, 59)
                )

                # Build a realistic cart of dishes
                cart = {}  # {mid: qty}

                # 55% chance of ordering Paneer Butter Masala (mid=16) so it stays #1 Most Selling Dish
                if random.random() < 0.55:
                    cart[16] = random.randint(1, 3)
                else:
                    main_choice = random.choice(paneer_dishes + veg_mains + non_veg_mains)
                    cart[main_choice] = random.randint(1, 2)

                # Add Indian Breads (Roti / Butter Naan / Garlic Naan) to go with Main Course
                bread_choice = random.choice(breads)
                cart[bread_choice] = random.randint(2, 6)

                # 60% chance to add a Starter or Soup
                if random.random() < 0.60:
                    starter_choice = random.choice(starters_soups)
                    cart[starter_choice] = random.randint(1, 2)

                # 45% chance to add Rice or Biryani
                if random.random() < 0.45:
                    rice_choice = random.choice(biryanis_rice)
                    cart[rice_choice] = random.randint(1, 2)

                # 40% chance to add Dessert or Beverage
                if random.random() < 0.40:
                    sweet_choice = random.choice(desserts_drinks)
                    cart[sweet_choice] = random.randint(1, 3)

                # Calculate order bill amount
                order_amt = sum(price_map.get(mid, 200.0) * qty for mid, qty in cart.items())

                # Create Order Header
                new_order = models.Order(
                    order_dt=order_dt,
                    cid=random.choice(customer_ids),
                    amt=round(order_amt, 2),
                    payment_method=random.choices(payment_modes, weights=payment_weights)[0],
                    order_status="Completed"
                )
                db.add(new_order)
                db.flush()  # Get order_id

                # Create Order Line Items
                for mid, qty in cart.items():
                    if mid in price_map:
                        db.add(models.OrderItem(
                            mid=mid,
                            qty=qty,
                            order_id=new_order.order_id
                        ))
                        total_items_created += 1

                day_revenue += order_amt
                grand_revenue += order_amt
                total_orders_created += 1

        # Commit all 365 days at once for high speed
        db.commit()

        print("=" * 60)
        print("1 YEAR OF SALES DATA POPULATED SUCCESSFULLY!")
        print(f"Total Days Covered   : 366 Days (Last 1 Year + Today)")
        print(f"Total Orders Created : {total_orders_created:,} Orders")
        print(f"Total Dishes Sold    : {total_items_created:,} Line Items")
        print(f"Total 1-Year Revenue : Rs. {grand_revenue:,.2f}")
        print("=" * 60)

    except Exception as e:
        db.rollback()
        print(f"Error populating sales data: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    generate_one_year_sales()