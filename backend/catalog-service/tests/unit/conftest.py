import os

# Read at import time by api/deps/db; importing app.main aborts without it.
os.environ.setdefault("DATABASE_CATALOG_URL", "postgresql://test:test@localhost:5432/test")
