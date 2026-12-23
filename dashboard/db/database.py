import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import BASE_DIR

engine = create_engine(
    url="sqlite:///" + os.path.join(BASE_DIR, "dashboard.db")
)

session_local = sessionmaker(bind=engine)

base = declarative_base()
