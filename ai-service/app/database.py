"""MongoDB access with an explicit offline mode for local development."""
import os
import logging

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()
logger = logging.getLogger(__name__)
MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv("MONGODB_DATABASE", "ai_document_intelligence")

client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=3000, connect=False) if MONGODB_URI else None
db = client[DATABASE_NAME] if client is not None else None
documents_collection = db["documents"] if db is not None else None
invoices_collection = db["invoices"] if db is not None else None
processing_history_collection = db["processing_history"] if db is not None else None


def database_available() -> bool:
    if client is None:
        return False
    try:
        client.admin.command("ping")
        return True
    except Exception as error:
        logger.warning("MongoDB is unavailable: %s", error)
        return False


def initialize_database() -> bool:
    """Initialize indexes if configured; absence of MongoDB does not block local use."""
    if client is None:
        logger.info("MONGODB_URI is not set; API is running without persistence")
        return False
    try:
        client.admin.command("ping")
        documents_collection.create_index("document_id", unique=True)
        invoices_collection.create_index([("invoice_number", 1), ("supplier_name", 1)])
        invoices_collection.create_index("document_id", unique=True)
        processing_history_collection.create_index([("document_id", 1), ("created_at", -1)])
        logger.info("Connected to MongoDB database %s", DATABASE_NAME)
        return True
    except Exception as error:
        logger.warning("MongoDB initialization failed; API will report storage unavailable: %s", error)
        return False
