from datetime import date
from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """Payload for registering a new user account."""

    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    """Payload for authenticating an existing user."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ProfileDetails(BaseModel):
    """Mutable profile attributes stored on the user document."""

    age: int | None = Field(default=None, ge=13, le=120)
    dob: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=30)
    bio: str | None = Field(default=None, max_length=500)

    @field_validator("dob")
    @classmethod
    def validate_dob(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        cleaned = value.strip()
        date.fromisoformat(cleaned)
        return cleaned

    @field_validator("phone", "bio")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class ProfileUpdateRequest(ProfileDetails):
    """Payload for updating the authenticated user's profile."""

    full_name: str = Field(..., min_length=2, max_length=100)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned


class UserPublic(BaseModel):
    """Sanitized user representation returned to the frontend."""

    id: str
    email: EmailStr
    full_name: str
    created_at: str


class AuthResponse(BaseModel):
    """Standard auth endpoint response."""

    message: str
    user: UserPublic


class ProfileResponse(BaseModel):
    """Full profile payload returned by GET and PUT /api/profile."""

    id: str
    email: EmailStr
    full_name: str
    profile: ProfileDetails
    created_at: str
    updated_at: str
