"""Pydantic schemas for API requests and responses."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ============================================================================
# Client Schemas
# ============================================================================


class ClientBase(BaseModel):
    """Base client schema."""

    wa_number: str
    name: Optional[str] = None


class ClientCreate(ClientBase):
    """Schema for creating a client."""

    pass


class ClientResponse(ClientBase):
    """Schema for client response."""

    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# JunkyardRep Schemas
# ============================================================================


class JunkyardRepBase(BaseModel):
    """Base junkyard rep schema."""

    wa_number: str
    name: Optional[str] = None
    yard_name: Optional[str] = None
    location: Optional[str] = None
    makes: Optional[list[str]] = None
    active: bool = True


class JunkyardRepCreate(JunkyardRepBase):
    """Schema for creating a junkyard rep."""

    pass


class JunkyardRepResponse(JunkyardRepBase):
    """Schema for junkyard rep response."""

    id: int

    class Config:
        from_attributes = True


# ============================================================================
# Request Schemas
# ============================================================================


class RequestBase(BaseModel):
    """Base request schema."""

    car_make: Optional[str] = None
    car_model: Optional[str] = None
    year: Optional[int] = None
    part_description: Optional[str] = None
    transmission_type: Optional[str] = None
    extra_notes: Optional[str] = None


class RequestCreate(RequestBase):
    """Schema for creating a request."""

    client_id: int


class RequestUpdate(BaseModel):
    """Schema for updating a request."""

    status: Optional[str] = None
    car_make: Optional[str] = None
    car_model: Optional[str] = None
    year: Optional[int] = None
    part_description: Optional[str] = None
    transmission_type: Optional[str] = None
    extra_notes: Optional[str] = None


class RequestResponse(RequestBase):
    """Schema for request response."""

    id: int
    client_id: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Offer Schemas
# ============================================================================


class OfferBase(BaseModel):
    """Base offer schema."""

    price: Optional[float] = None
    currency: Optional[str] = "USD"
    condition: Optional[str] = None
    mileage: Optional[int] = None
    warranty: Optional[str] = None
    photo_urls: Optional[list[str]] = None


class OfferCreate(OfferBase):
    """Schema for creating an offer."""

    request_id: int
    junkyard_rep_id: int


class OfferUpdate(BaseModel):
    """Schema for updating an offer."""

    status: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    condition: Optional[str] = None
    mileage: Optional[int] = None
    warranty: Optional[str] = None
    photo_urls: Optional[list[str]] = None


class OfferResponse(OfferBase):
    """Schema for offer response."""

    id: int
    request_id: int
    junkyard_rep_id: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class OfferDetailResponse(OfferResponse):
    """Detailed offer response with junkyard rep info."""

    junkyard_rep: Optional[JunkyardRepResponse] = None


# ============================================================================
# Negotiation Schemas
# ============================================================================


class NegotiationBase(BaseModel):
    """Base negotiation schema."""

    client_last_offer: Optional[float] = None
    jyr_last_offer: Optional[float] = None
    final_price: Optional[float] = None


class NegotiationCreate(NegotiationBase):
    """Schema for creating a negotiation."""

    offer_id: int


class NegotiationUpdate(BaseModel):
    """Schema for updating a negotiation."""

    status: Optional[str] = None
    client_last_offer: Optional[float] = None
    jyr_last_offer: Optional[float] = None
    final_price: Optional[float] = None


class NegotiationResponse(NegotiationBase):
    """Schema for negotiation response."""

    id: int
    offer_id: int
    status: str
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Webhook Schemas
# ============================================================================


class WebhookMessageIn(BaseModel):
    """Schema for incoming webhook message from 360Messenger."""

    sender_phone: str = Field(..., description="Phone number of the sender")
    message_text: str = Field(..., description="Text content of the message")
    timestamp: Optional[datetime] = None
    raw_payload: Optional[dict] = None


# ============================================================================
# LLM Response Schemas
# ============================================================================


class ParsedClientRequest(BaseModel):
    """Parsed structure from client's free-text request."""

    car_make: Optional[str] = None
    car_model: Optional[str] = None
    year: Optional[int] = None
    part_description: Optional[str] = None
    transmission_type: Optional[str] = None
    extra_notes: Optional[str] = None


class JyrMessageClassification(BaseModel):
    """Classification of a JYR's message."""

    message_type: str  # YES_NO_AVAILABILITY, DETAILS, NEGOTIATION_REPLY
    availability: Optional[bool] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    condition: Optional[str] = None
    mileage: Optional[int] = None
    warranty: Optional[str] = None
    accept_offer: Optional[bool] = None
    counter_price: Optional[float] = None


class ClientNegotiationParsed(BaseModel):
    """Parsed client negotiation message."""

    client_action: str  # ACCEPT_OFFER, COUNTER_OFFER, ASK_QUESTION, CANCEL, UNKNOWN
    chosen_offer_id: Optional[int] = None
    counter_price: Optional[float] = None
    question: Optional[str] = None
