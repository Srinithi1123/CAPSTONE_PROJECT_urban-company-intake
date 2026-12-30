import os
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

default_db = "sqlite:////tmp/service.db" if os.getenv("VERCEL") else "sqlite:///./service.db"
raw_url = os.getenv("DATABASE_URL", default_db).strip()
raw_url = re.sub(r"^psql\s+", "", raw_url).strip("'\"")

if raw_url.startswith("postgres://"):
    raw_url = raw_url.replace("postgres://", "postgresql://", 1)

if raw_url.startswith("postgresql://"):
    parsed = urlparse(raw_url)
    query_params = [(k, v) for k, v in parse_qsl(parsed.query) if k != "channel_binding"]
    raw_url = urlunparse(parsed._replace(query=urlencode(query_params)))

if raw_url.startswith("sqlite"):
    engine = create_engine(raw_url, connect_args={"check_same_thread": False})
else:
    engine = create_engine(raw_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()