from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Scenario(str, Enum):
    interview = "interview"
    learning = "learning"
    customer_service = "customer_service"
    hri = "hri"
    custom = "custom"


class SessionStatus(str, Enum):
    active = "active"
    paused = "paused"
    ended = "ended"


class Scope(str, Enum):
    audio = "audio"
    video = "video"
    behavior = "behavior"
    report = "report"


class EmotionLabel(str, Enum):
    happy = "happy"
    sad = "sad"
    angry = "angry"
    fear = "fear"
    surprise = "surprise"
    disgust = "disgust"
    neutral = "neutral"
    uncertain = "uncertain"


class Trend30s(str, Enum):
    up = "up"
    down = "down"
    stable = "stable"


class RiskEventType(str, Enum):
    low_mood = "low_mood"
    stress_spike = "stress_spike"
    attention_drop = "attention_drop"


class RiskEventLevel(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class ConsentState(BaseModel):
    granted: bool
    scope: list[Scope]
    timestamp: datetime
    revoked_reason: str | None = None


class CreateSessionRequest(BaseModel):
    user_id: str
    scenario: Scenario
    consent: ConsentState
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateSessionResponse(BaseModel):
    session_id: UUID
    status: SessionStatus
    created_at: datetime


class GetSessionResponse(BaseModel):
    session_id: UUID
    status: SessionStatus
    consent: ConsentState
    started_at: datetime
    ended_at: datetime | None = None
    model_version: str | None = None


class ConsentUpdateRequest(BaseModel):
    consent: ConsentState


class ConsentUpdateResponse(BaseModel):
    session_id: UUID
    consent: ConsentState


class WindowMeta(BaseModel):
    window_id: str
    start_ts: datetime
    end_ts: datetime
    sync_error_ms: float = Field(ge=0)


class VideoFeaturePayload(BaseModel):
    video_frame_base64: str = Field(
        min_length=100,
        description="JPEG/PNG 视频帧的 base64 编码",
    )


class AudioFeaturePayload(BaseModel):
    audio_data_base64: str = Field(
        min_length=100,
        description="WAV 或 PCM 音频数据的 base64 编码",
    )
    sample_rate_hz: int = Field(
        default=16000,
        description="音频采样率",
    )

    @model_validator(mode="after")
    def validate_sample_rate(self) -> "AudioFeaturePayload":
        allowed = {8000, 16000, 24000, 48000}
        if self.sample_rate_hz not in allowed:
            raise ValueError("sample_rate_hz must be one of 8000/16000/24000/48000")
        return self


class BehaviorFeaturePayload(BaseModel):
    event_count: int = Field(default=0, ge=0)
    active_time_ms: int = Field(default=0, ge=0)
    error_count: int = Field(default=0, ge=0)


class AnalyzeWindowRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    session_id: UUID
    window: WindowMeta
    video: VideoFeaturePayload
    audio: AudioFeaturePayload
    behavior: BehaviorFeaturePayload
    hints: dict[str, Any] = Field(default_factory=dict)


class VadScore(BaseModel):
    valence: float = Field(ge=-1, le=1)
    arousal: float = Field(ge=-1, le=1)
    dominance: float = Field(ge=-1, le=1)


class RiskEvent(BaseModel):
    type: RiskEventType
    level: RiskEventLevel
    started_at: datetime
    duration_ms: int = Field(ge=0)


class QualityFlag(BaseModel):
    audio_ok: bool
    video_ok: bool
    behavior_ok: bool
    low_confidence_reason: str | None = None


class ModalityWeight(BaseModel):
    audio: float = Field(ge=0, le=1)
    video: float = Field(ge=0, le=1)
    behavior: float = Field(ge=0, le=1)


class AnalyzeWindowResponse(BaseModel):
    session_id: UUID
    window_id: str
    emotion_label: EmotionLabel
    vad_score: VadScore
    confidence: float = Field(ge=0, le=1)
    quality_flag: QualityFlag
    modality_weight: ModalityWeight
    trend_30s: Trend30s
    events: list[RiskEvent] = Field(default_factory=list)


class LatestStateResponse(BaseModel):
    session_id: UUID
    updated_at: datetime
    state: AnalyzeWindowResponse


class FeedbackRequest(BaseModel):
    window_id: str
    reviewer_id: str
    corrected_label: EmotionLabel
    notes: str | None = None


class AcceptedResponse(BaseModel):
    accepted: bool
    trace_id: str


class SessionReportResponse(BaseModel):
    session_id: UUID
    generated_at: datetime
    distribution: dict[str, float]
    key_events: list[RiskEvent]
    quality_summary: dict[str, float] = Field(default_factory=dict)
    recommendation: list[str] = Field(default_factory=list)


class DeletionAcceptedResponse(BaseModel):
    accepted: bool
    deletion_job_id: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    trace_id: str | None = None


class SessionRecord(BaseModel):
    session_id: UUID
    user_id: str
    scenario: Scenario
    consent: ConsentState
    status: SessionStatus
    created_at: datetime
    started_at: datetime
    ended_at: datetime | None = None
    model_version: str = "omni-v1"


class WindowResultRecord(BaseModel):
    session_id: UUID
    window_id: str
    result: AnalyzeWindowResponse
    created_at: datetime
