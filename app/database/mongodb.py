from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.core.config import get_settings


settings = get_settings()


# Create MongoDB client
client = MongoClient(
    settings.mongo_url,
    serverSelectionTimeoutMS=5000,
)


# Select application database
database = client["shramii_db"]


def get_mongo_db():
    """
    Return the MongoDB database instance.
    """
    return database


def test_mongodb_connection() -> bool:
    """
    Verify communication with MongoDB.
    """
    try:
        client.admin.command("ping")
        return True

    except PyMongoError as exc:
        print(f"MongoDB connection failed: {exc}")
        return False