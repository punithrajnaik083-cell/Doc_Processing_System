from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class ValidationFlagSchema(BaseModel):
    id: Optional[UUID] = None
    level: str
    code: str
    field: Optional[str] = None
    message: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ProcessingEventSchema(BaseModel):
    id: Optional[UUID] = None
    stage: str
    message: str
    duration_ms: Optional[int] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ExtractedFieldsSchema(BaseModel):
    doc_no: Optional[str] = None
    doc_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    place_of_supply: Optional[str] = None
    subtotal: Optional[str] = None
    cgst: Optional[str] = None
    sgst: Optional[str] = None
    igst: Optional[str] = None
    round_off: Optional[str] = None
    total: Optional[str] = None
    currency: str = "INR"
    tracking_number: Optional[str] = None
    transporter: Optional[str] = None
    financial_year: Optional[str] = None
    sources: dict[str, str] = Field(default_factory=dict)
    ai_note: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentSummary(BaseModel):
    id: UUID
    filename: str
    status: str
    doc_type: Optional[str] = None
    vendor_name: Optional[str] = None
    doc_no: Optional[str] = None
    doc_date: Optional[str] = None
    total: Optional[str] = None
    error_count: int = 0
    warning_count: int = 0
    created_at: datetime
    failure_reason: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentListResponse(BaseModel):
    items: list[DocumentSummary]
    total: int

    model_config = ConfigDict(from_attributes=True)

class BankTransactionSchema(BaseModel):
    transaction_date: Optional[str] = None
    description: Optional[str] = None
    debit: Optional[float] = None
    credit: Optional[float] = None
    balance: Optional[float] = None
    reference: Optional[str] = None


class BankStatementSchema(BaseModel):
    account_holder: Optional[str] = None
    account_number: Optional[str] = None
    statement_period_start: Optional[str] = None
    statement_period_end: Optional[str] = None
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None
    transactions: list[BankTransactionSchema] = Field(default_factory=list)    


class DocumentDetail(BaseModel):
    id: UUID
    user_id: UUID
    batch_id: Optional[UUID] = None
    filename: str
    ext: str
    mime_type: str
    size_bytes: int
    sha256: str
    page_count: Optional[int] = None
    status: str
    failure_stage: Optional[str] = None
    failure_reason: Optional[str] = None
    doc_type: Optional[str] = None
    read_method: Optional[str] = None
    ocr_confidence: Optional[float] = None
    engine: Optional[str] = None
    ai_model: Optional[str] = None
    ai_input_tokens: int = 0
    ai_output_tokens: int = 0
    attempts: int = 0
    processing_ms: Optional[int] = None
    claimed_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    fields: Optional[ExtractedFieldsSchema] = None
    bank_statement: Optional[BankStatementSchema] = None
    flags: list[ValidationFlagSchema] = Field(default_factory=list)
    events: list[ProcessingEventSchema] = Field(default_factory=list)
    preview_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class DocumentFieldEditRequest(BaseModel):
    doc_no: Optional[str] = None
    doc_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_gstin: Optional[str] = None
    buyer_name: Optional[str] = None
    buyer_gstin: Optional[str] = None
    place_of_supply: Optional[str] = None
    subtotal: Optional[str] = None
    cgst: Optional[str] = None
    sgst: Optional[str] = None
    igst: Optional[str] = None
    round_off: Optional[str] = None
    total: Optional[str] = None
    currency: Optional[str] = None

class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: Optional[str] = Field(default=None, max_length=255)

class RegistrationResponse(BaseModel):
    message: str
    email: str


class EmailVerificationRequest(BaseModel):
    token: str = Field(min_length=1)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: UUID
    email: str
    full_name: Optional[str] = None
    is_active: bool
    is_verified: bool
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic

class FirebaseLogin(BaseModel):
    id_token: str = Field(min_length=1)
