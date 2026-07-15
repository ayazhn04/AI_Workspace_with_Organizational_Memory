"""Use in-memory SQLite for tests."""
import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
