import csv
from database import SessionLocal, engine
import models

models.Base.metadata.create_all(bind=engine)

def seed_master_data():
    db = SessionLocal()
    try:
        # 1. Load Categories
        with open("data/categories.csv", mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                if not db.query(models.Category).filter_by(cat_id=int(row["cat_id"])).first():
                    db.add(models.Category(cat_id=int(row["cat_id"]), cname=row["cname"]))
        db.commit()

        # 2. Load Sub-Categories
        with open("data/sub_categories.csv", mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                if not db.query(models.SubCategory).filter_by(scid=int(row["scid"])).first():
                    db.add(models.SubCategory(
                        scid=int(row["scid"]),
                        cat_id=int(row["cat_id"]),
                        name=row["name"]
                    ))
        db.commit()

        # 3. Load Menu Items
        with open("data/menu.csv", mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                if not db.query(models.Menu).filter_by(mid=int(row["mid"])).first():
                    db.add(models.Menu(
                        mid=int(row["mid"]),
                        name=row["name"],
                        scid=int(row["scid"]),
                        price=float(row["price"]),
                        is_available=row["is_available"].lower() == "true"
                    ))
        db.commit()

        # 4. Load Customers
        with open("data/customers.csv", mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                if not db.query(models.Customer).filter_by(cid=int(row["cid"])).first():
                    db.add(models.Customer(
                        cid=int(row["cid"]),
                        cname=row["cname"],
                        ph=row["ph"],
                        email=row["email"]
                    ))
        db.commit()
        print("All 4 CSV files (Categories, Sub-Categories, Menu, and Customers) loaded into MySQL!")

    except Exception as e:
        db.rollback()
        print(f"Error seeding data: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_master_data()