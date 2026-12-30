"""Data contracts: what each source promises. A row that breaks one goes to quarantine."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a new, unannounced column is a contract break


class Line(Contract):
    sku: str = Field(pattern=r"^SKU-\d{4}$")
    qty: int = Field(gt=0)
    unit_price_cents: int = Field(gt=0)


class Order(Contract):
    order_id: str = Field(min_length=1)
    customer_email: str
    ordered_at: datetime
    updated_at: datetime
    status: Literal["placed", "shipped", "cancelled"]
    currency: Literal["EUR"]
    channel: str
    lines: list[Line] = Field(min_length=1)
    subtotal_cents: int
    shipping_cents: int = Field(ge=0)
    tax_cents: int = Field(ge=0)

    @model_validator(mode="after")
    def lines_add_up(self):
        if sum(x.qty * x.unit_price_cents for x in self.lines) != self.subtotal_cents:
            raise ValueError("subtotal does not equal the sum of the lines")
        return self


class Refund(Contract):
    refund_id: str
    order_id: str
    amount_cents: int = Field(gt=0)
    refunded_at: datetime


class Event(Contract):
    event_id: str
    event_name: Literal["view_item", "add_to_cart", "purchase"]
    session_id: str
    event_at: datetime
    transaction_id: str | None
    value_cents: int | None

    @model_validator(mode="after")
    def purchase_has_value(self):
        if self.event_name == "purchase" and (not self.transaction_id or self.value_cents is None):
            raise ValueError("purchase without transaction_id or value")
        return self


class Product(Contract):
    sku: str
    name: str
    category: str
    price_cents: int = Field(gt=0)
    cost_cents: int = Field(gt=0)
    effective_from: date


CONTRACTS = {"orders": Order, "refunds": Refund, "events": Event, "products": Product}
