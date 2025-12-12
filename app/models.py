"""SQLAlchemy ORM models for the application."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    ARRAY,
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Client(Base):
    """Client who requests auto parts."""

    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wa_number: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )

    # Relationships
    requests: Mapped[list["Request"]] = relationship(back_populates="client")

    def __repr__(self) -> str:
        return f"<Client(id={self.id}, wa_number={self.wa_number}, name={self.name})>"


class JunkyardRep(Base):
    """Junkyard representative who provides offers."""

    __tablename__ = "junkyard_reps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wa_number: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    yard_name: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    makes: Mapped[Optional[list[str]]] = mapped_column(ARRAY(String), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    offers: Mapped[list["Offer"]] = relationship(back_populates="junkyard_rep")

    def __repr__(self) -> str:
        return f"<JunkyardRep(id={self.id}, yard_name={self.yard_name}, wa_number={self.wa_number})>"


class Request(Base):
    """Auto part request from a client."""

    __tablename__ = "requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('NEW', 'COLLECTING_OFFERS', 'NEGOTIATING', 'COMPLETED', 'CANCELLED')"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), nullable=False)
    car_make: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    car_model: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    part_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    transmission_type: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    extra_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String, default="NEW", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )

    # Relationships
    client: Mapped[Client] = relationship(back_populates="requests")
    offers: Mapped[list["Offer"]] = relationship(back_populates="request")

    def __repr__(self) -> str:
        return f"<Request(id={self.id}, client_id={self.client_id}, status={self.status})>"


class Offer(Base):
    """Offer from a junkyard rep for a specific request."""

    __tablename__ = "offers"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_CLIENT', 'CLIENT_SELECTED', 'REJECTED', 'ACCEPTED', 'LOST')"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"), nullable=False)
    junkyard_rep_id: Mapped[int] = mapped_column(
        ForeignKey("junkyard_reps.id"), nullable=False
    )
    price: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String, default="USD", nullable=True)
    condition: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    mileage: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    warranty: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    photo_urls: Mapped[Optional[list[str]]] = mapped_column(ARRAY(String), nullable=True)
    status: Mapped[str] = mapped_column(String, default="PENDING_CLIENT", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )

    # Relationships
    request: Mapped[Request] = relationship(back_populates="offers")
    junkyard_rep: Mapped[JunkyardRep] = relationship(back_populates="offers")
    negotiations: Mapped[list["Negotiation"]] = relationship(back_populates="offer")

    def __repr__(self) -> str:
        return f"<Offer(id={self.id}, request_id={self.request_id}, junkyard_rep_id={self.junkyard_rep_id}, status={self.status})>"


class Negotiation(Base):
    """Negotiation state for an accepted offer."""

    __tablename__ = "negotiations"

    __table_args__ = (CheckConstraint("status IN ('ONGOING', 'AGREED', 'CANCELLED')"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    offer_id: Mapped[int] = mapped_column(ForeignKey("offers.id"), nullable=False)
    client_last_offer: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    jyr_last_offer: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    final_price: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    status: Mapped[str] = mapped_column(String, default="ONGOING", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    offer: Mapped[Offer] = relationship(back_populates="negotiations")

    def __repr__(self) -> str:
        return f"<Negotiation(id={self.id}, offer_id={self.offer_id}, status={self.status})>"
