from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, Field, field_validator


class LinkCreateRequest(BaseModel):
    original_url: AnyHttpUrl = Field(..., description="Kisaltilacak hedef URL (http:// veya https://)")
    title: str | None = Field(default=None, max_length=120, description="Link icin istege bagli aciklama")
    custom_code: str | None = Field(
        default=None,
        min_length=3,
        max_length=24,
        description="Istege bagli ozel kisa kod (yalnizca harf, rakam, tire veya alt cizgi)",
    )

    @field_validator("custom_code")
    @classmethod
    def validate_custom_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
        if not all(ch in allowed for ch in cleaned):
            raise ValueError("Ozel kod yalnizca harf, rakam, '-' ve '_' icerebilir.")
        return cleaned


class LinkResponse(BaseModel):
    id: int
    short_code: str
    short_url: str
    original_url: str
    title: str | None
    created_at: datetime
    click_count: int


class ClickEventResponse(BaseModel):
    id: int
    clicked_at: datetime
    browser: str
    user_agent: str
    ip_hash: str


class LinkAnalyticsResponse(BaseModel):
    short_code: str
    original_url: str
    title: str | None
    total_clicks: int
    browser_breakdown: dict[str, int]
    recent_clicks: list[ClickEventResponse]


class ReportFileInfo(BaseModel):
    filename: str
    size_bytes: int
    created_at: datetime
    download_url: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    deployment_model: str
    environment_note: str
    hostname: str
    database_engine: str
    storage_dir: str
    storage_writable: bool
    total_links: int
    total_clicks: int
