import os

# The app reads required settings at import time; tests use a throwaway SQLite
# database and never touch Redis.
os.environ.setdefault('DATABASE_URL', 'sqlite+pysqlite:///:memory:')
os.environ.setdefault('REDIS_URL', 'redis://127.0.0.1:6379/15')
os.environ.setdefault('JWT_SECRET', 'test-secret')
