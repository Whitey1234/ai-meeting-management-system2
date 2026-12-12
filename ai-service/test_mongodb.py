
from app.database import initialize_database, db

try:
    initialize_database()

    print("\nDatabase:", db.name)
    print("Collections:", db.list_collection_names())

except Exception as error:
    print("MongoDB connection failed:", str(error))

