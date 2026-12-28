import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Principal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sub: uuid.UUID
    email: EmailStr | None = None
    email_verified: bool = False
    roles: list[str] = Field(default_factory=list)
