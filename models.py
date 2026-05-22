"""
SQLAlchemy modely + Store fasáda.

`Store` zachovává stejné API jako dřívější JSON store
(items / sections / get / create / update / delete / count_in_section),
takže view vrstva (app.py) se nemusí měnit.
"""

from __future__ import annotations

from typing import Any

from flask_login import UserMixin
from sqlalchemy import JSON, ForeignKey, String, Integer, select, func, desc
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from db import Base, SessionLocal


# ──────────────────────────── modely ────────────────────────────
class User(Base, UserMixin):
    """Uživatel — autentizace přes Flask-Login."""
    __tablename__ = "users"

    id:            Mapped[int] = mapped_column(primary_key=True)
    username:      Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name:          Mapped[str] = mapped_column(String(120), default="")
    email:         Mapped[str] = mapped_column(String(160), default="")
    role:          Mapped[str] = mapped_column(String(40), default="member")
    initials:      Mapped[str] = mapped_column(String(6), default="")
    color:         Mapped[str] = mapped_column(String(16), default="#1a1612")
    password_hash: Mapped[str] = mapped_column(String(256), default="")

    # ── pomocné metody ───────────────────────────────────────
    def set_password(self, raw: str) -> None:
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return bool(self.password_hash) and check_password_hash(self.password_hash, raw)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "username": self.username,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "initials": self.initials,
            "color": self.color,
        }


class Section(Base):
    __tablename__ = "sections"

    id:       Mapped[int] = mapped_column(primary_key=True)
    name:     Mapped[str] = mapped_column(String(80))
    subtitle: Mapped[str] = mapped_column(String(160), default="")

    items: Mapped[list["Item"]] = relationship(
        back_populates="section_ref",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "subtitle": self.subtitle}


class Item(Base):
    __tablename__ = "items"

    id:      Mapped[int] = mapped_column(primary_key=True)
    title:   Mapped[str] = mapped_column(String(200))
    sub:     Mapped[str] = mapped_column(String(400), default="")
    section: Mapped[int] = mapped_column(ForeignKey("sections.id"), index=True)
    status:  Mapped[str] = mapped_column(String(16), default="open", index=True)
    tag:     Mapped[str] = mapped_column(String(40), default="Návrh")
    tagN:    Mapped[int] = mapped_column(Integer, default=1)
    who:     Mapped[list[str]] = mapped_column(JSON, default=list)   # ["KŠ","JN"]
    date:    Mapped[str] = mapped_column(String(40), default="dnes")

    section_ref: Mapped[Section] = relationship(back_populates="items")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "sub": self.sub,
            "section": self.section,
            "status": self.status,
            "tag": self.tag,
            "tagN": self.tagN,
            "who": list(self.who or []),
            "date": self.date,
        }


# ──────────────────────────── Store ────────────────────────────
ALLOWED_FIELDS = {"title", "sub", "section", "status", "tag", "tagN", "who", "date"}


class Store:
    """Fasáda nad SQLAlchemy session. API zůstává jako u JSON storu."""

    # ── read ──────────────────────────────────────────────────
    def sections(self) -> list[dict[str, Any]]:
        with SessionLocal() as s:
            rows = s.scalars(select(Section).order_by(Section.id)).all()
            return [r.to_dict() for r in rows]

    def items(self) -> list[dict[str, Any]]:
        with SessionLocal() as s:
            rows = s.scalars(select(Item).order_by(desc(Item.id))).all()
            return [r.to_dict() for r in rows]

    def get(self, item_id: int) -> dict[str, Any] | None:
        with SessionLocal() as s:
            it = s.get(Item, item_id)
            return it.to_dict() if it else None

    def count_in_section(self, section_id: int) -> int:
        with SessionLocal() as s:
            return s.scalar(
                select(func.count()).select_from(Item).where(Item.section == section_id)
            ) or 0

    # ── filtrovaný dotaz (volitelné, využije ho app.py) ──────
    def items_filtered(
        self,
        section: int | None = None,
        status: str | None = None,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(Item).order_by(desc(Item.id))
        if section is not None:
            stmt = stmt.where(Item.section == section)
        if status and status != "all":
            stmt = stmt.where(Item.status == status)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(
                func.lower(Item.title).like(like) | func.lower(Item.sub).like(like)
            )
        with SessionLocal() as s:
            return [r.to_dict() for r in s.scalars(stmt).all()]

    # ── write ─────────────────────────────────────────────────
    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        with SessionLocal() as s:
            it = Item(
                title=data.get("title", "").strip(),
                sub=(data.get("sub") or "").strip(),
                section=int(data.get("section", 1)),
                status=data.get("status", "open"),
                tag=data.get("tag", "Návrh"),
                tagN=int(data.get("tagN", 1)),
                who=list(data.get("who") or []),
                date=data.get("date", "dnes"),
            )
            s.add(it)
            s.commit()
            s.refresh(it)
            return it.to_dict()

    def update(self, item_id: int, patch: dict[str, Any]) -> dict[str, Any] | None:
        with SessionLocal() as s:
            it = s.get(Item, item_id)
            if not it:
                return None
            for k, v in patch.items():
                if k in ALLOWED_FIELDS:
                    setattr(it, k, v)
            s.commit()
            s.refresh(it)
            return it.to_dict()

    def delete(self, item_id: int) -> bool:
        with SessionLocal() as s:
            it = s.get(Item, item_id)
            if not it:
                return False
            s.delete(it)
            s.commit()
            return True
