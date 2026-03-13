"""
ClinicFlow — pytest Configuration

conftest.py is automatically loaded by pytest before any test file.
Fixtures defined here are available to all tests without importing.
"""

import os
import sys

# Ensure the backend root is in Python path
# This allows: from app.core.config import settings  (in any test)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set test environment BEFORE importing app modules
# This ensures Settings loads test values, not production values
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://clinicflow:password@localhost:5432/clinicflow_test"
)
os.environ.setdefault(
    "DATABASE_URL_SYNC", "postgresql+psycopg2://clinicflow:password@localhost:5432/clinicflow_test"
)
os.environ.setdefault("SECRET_KEY", "test_secret_key_at_least_32_characters_long_for_testing")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")  # DB 15 for tests

