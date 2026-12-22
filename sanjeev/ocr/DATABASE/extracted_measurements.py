
import os
import mysql.connector
import pandas as pd
from dotenv import load_dotenv

# Load AWS database credentials
load_dotenv()

# Create a fresh database connection
cnx = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME"),
    port=int(os.getenv("DB_PORT", 3306))
)


def get_details():
    query = "SELECT * FROM extracted_measurements"
    df = pd.read_sql(query, cnx)
    return df

obj=get_details()
print(obj)
