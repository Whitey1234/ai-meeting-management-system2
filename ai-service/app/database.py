
import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv(
    "MONGODB_DATABASE",
    "ai_document_intelligence"
)

if not MONGODB_URI:
    raise ValueError("MONGODB_URI not found in .env")

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=10000
)

# Database selection
db = client[DATABASE_NAME]

# Collections
documents_collection = db["documents"]
invoices_collection = db["invoices"]
processing_history_collection = db["processing_history"]


def initialize_database():
    # Check MongoDB connection
    client.admin.command("ping")

    # Create collections if they don't exist
    existing_collections = db.list_collection_names()

    required_collections = [
        "documents",
        "invoices",
        "processing_history"
    ]

    for collection_name in required_collections:
        if collection_name not in existing_collections:
            db.create_collection(collection_name)
            print(f"Created collection: {collection_name}")

    # Create useful indexes
    documents_collection.create_index("document_id", unique=True)
    invoices_collection.create_index("invoice_number")
    invoices_collection.create_index("supplier_name")
    processing_history_collection.create_index("document_id")

    print(f"Connected to MongoDB: {DATABASE_NAME}")
