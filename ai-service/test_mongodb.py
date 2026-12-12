from app import database


def test_database_initialization_is_safe_when_mongodb_is_not_configured(monkeypatch):
    monkeypatch.setattr(database, "client", None)
    assert database.initialize_database() is False
