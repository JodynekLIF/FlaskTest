"""
Databázová vrstva — SQLAlchemy 2.x + SQLite.

Soubor `archiver.db` se vytvoří automaticky vedle aplikace.
Pro produkční nasazení stačí změnit DATABASE_URL na Postgres
(např. postgresql+psycopg://user:pass@host/db) a vše ostatní
funguje beze změny.
"""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_URL = f"sqlite:///{BASE_DIR / 'archiver.db'}"
DATABASE_URL = os.environ.get("DATABASE_URL", DEFAULT_URL)


class Base(DeclarativeBase):
    """Společný base class pro všechny ORM modely."""


# `check_same_thread=False` — Flask development server pouští requesty
# v různých vláknech; pro SQLite je to bezpečné, dokud nepíše více
# vláken najednou (což u téhle malé aplikace nehrozí).
engine = create_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    future=True,
)


def init_db() -> None:
    """Vytvoří všechny tabulky (pokud ještě neexistují)."""
    # importem se zaregistrují modely u Base.metadata
    from models import Section, Item, User  # noqa: F401
    Base.metadata.create_all(engine)
