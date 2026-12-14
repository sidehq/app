import os

# Read at import time by app.db; importing app.main aborts without it.
os.environ.setdefault("DATABASE_ANALYTICS_URL", "postgresql://test:test@localhost:5432/test")
