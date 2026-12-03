from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import os
from dotenv import load_dotenv

load_dotenv()

# MariaDB connection settings, see .env_example
_required = ["DBUSER", "DBPW", "DBURL", "DBNAME"]
_missing = [key for key in _required if not os.getenv(key)]
if _missing:
    raise RuntimeError(f"Missing database settings in environment/.env: {', '.join(_missing)}")

DATABASE_URL = (
    f"mysql+pymysql://{os.getenv('DBUSER')}:{os.getenv('DBPW')}"
    f"@{os.getenv('DBURL')}/{os.getenv('DBNAME')}?charset=utf8mb4"
)

# pool_pre_ping avoids errors from connections MariaDB has closed after being idle
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
