
from pydantic import BaseModel, Field, field_validator


class BillingRecord(BaseModel):
    """One cloud billing entry."""

    month: str
    service: str
    resource_id: str
    region: str
    usage_type: str

    usage_quantity: float = Field(ge=0)
    unit: str

    cost_inr: float = Field(ge=0)

    description: str = ""


class BillingData(BaseModel):
    """Complete synthetic billing dataset."""

    records: list[BillingRecord] = Field(
        min_length=12,
        max_length=20
    )

    @field_validator("records")
    @classmethod
    def validate_records(cls, records):
        if not records:
            raise ValueError("Billing records cannot be empty")

        return records
