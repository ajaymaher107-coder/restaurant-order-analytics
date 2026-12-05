import pymysql
import pymysql.cursors

def get_db_connection():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="root",     
        database="restaurant_db",
        port=3306,
        cursorclass=pymysql.cursors.DictCursor
    )