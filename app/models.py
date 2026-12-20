from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ShortLink(Base):
    """Kisaltilmis URL kayitlari tablosu."""

    __tablename__ = "short_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    short_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    original_url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    clicks: Mapped[list["ClickEvent"]] = relationship(
        "ClickEvent",
        back_populates="link",
        cascade="all, delete-orphan",
        order_by="ClickEvent.clicked_at.desc()",
    )


class ClickEvent(Base):
    """Her yonlendirmede kaydedilen tiklama analitik olaylari tablosu."""

    __tablename__ = "click_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    link_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("short_links.id", ondelete="CASCADE"), index=True, nullable=False
    )
    clicked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    user_agent: Mapped[str] = mapped_column(String(255), default="Bilinmiyor", nullable=False)
    browser: Mapped[str] = mapped_column(String(64), default="Diger", nullable=False)
    ip_hash: Mapped[str] = mapped_column(String(16), default="anonim", nullable=False)

    link: Mapped[ShortLink] = relationship("ShortLink", back_populates="clicks")
