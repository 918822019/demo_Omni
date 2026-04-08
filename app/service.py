from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.models import (
    AcceptedResponse,
    AnalyzeWindowRequest,
    AnalyzeWindowResponse,
    ConsentState,
    CreateSessionRequest,
    CreateSessionResponse,
    DeletionAcceptedResponse,
    EmotionLabel,
    FeedbackRequest,
    GetSessionResponse,
    LatestStateResponse,
    ModalityWeight,
    QualityFlag,
    RiskEvent,
    RiskEventLevel,
    RiskEventType,
    SessionRecord,
    SessionReportResponse,
    SessionStatus,
    Trend30s,
    VadScore,
    WindowResultRecord,
)
from app.omni_inference import infer_emotion


class InMemoryStore:
    def __init__(self) -> None:
        self.sessions: dict[UUID, SessionRecord] = {}
        self.latest_result: dict[UUID, WindowResultRecord] = {}
        self.results: dict[UUID, list[WindowResultRecord]] = {}
        self.feedbacks: dict[UUID, list[FeedbackRequest]] = {}


store = InMemoryStore()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_session(request: CreateSessionRequest) -> CreateSessionResponse:
    now = utc_now()
    session_id = uuid4()
    record = SessionRecord(
        session_id=session_id,
        user_id=request.user_id,
        scenario=request.scenario,
        consent=request.consent,
        status=SessionStatus.active,
        created_at=now,
        started_at=now,
    )
    store.sessions[session_id] = record
    store.results[session_id] = []
    store.feedbacks[session_id] = []
    return CreateSessionResponse(
        session_id=session_id, status=SessionStatus.active, created_at=now
    )


def get_session(session_id: UUID) -> GetSessionResponse:
    record = store.sessions.get(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
    return GetSessionResponse(
        session_id=record.session_id,
        status=record.status,
        consent=record.consent,
        started_at=record.started_at,
        ended_at=record.ended_at,
        model_version=record.model_version,
    )


def update_consent(session_id: UUID, consent: ConsentState) -> ConsentState:
    record = store.sessions.get(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
    record.consent = consent
    if not consent.granted:
        record.status = SessionStatus.paused
    return consent


def delete_session_data(session_id: UUID) -> DeletionAcceptedResponse:
    record = store.sessions.get(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
    record.status = SessionStatus.ended
    record.ended_at = utc_now()
    job_id = f"del-{uuid4()}"
    return DeletionAcceptedResponse(accepted=True, deletion_job_id=job_id)


def _ensure_realtime_allowed(record: SessionRecord) -> None:
    if record.status == SessionStatus.ended:
        raise HTTPException(status_code=409, detail="SESSION_CONFLICT")
    if not record.consent.granted:
        raise HTTPException(status_code=423, detail="CONSENT_REQUIRED")


async def analyze_window(request: AnalyzeWindowRequest) -> AnalyzeWindowResponse:
    """
    端到端情绪分析：直接调用 Qwen-Omni 推理

    流程：
    1. 检查会话状态和同意
    2. 解码 base64 视频帧和音频数据
    3. 调用 Omni 推理获取情绪标签和 VAD 分数
    4. 计算趋势和风险事件
    5. 存储结果并返回
    """
    session = store.sessions.get(request.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
    _ensure_realtime_allowed(session)

    # 调用 Qwen-Omni 推理
    omni_result = await infer_emotion(
        request.video.video_frame_base64,
        request.audio.audio_data_base64,
        request.audio.sample_rate_hz,
    )

    # 将 Omni 输出转换为响应模型
    label = EmotionLabel(omni_result["emotion"])
    vad = VadScore(
        valence=omni_result["valence"],
        arousal=omni_result["arousal"],
        dominance=omni_result["dominance"],
    )
    confidence = omni_result["confidence"]

    # 简化的质量标志（假设 Omni 已处理质量检查）
    quality = QualityFlag(
        audio_ok=True,
        video_ok=True,
        behavior_ok=True,
        low_confidence_reason=None if confidence > 0.5 else "omni_low_confidence",
    )

    # 均匀分布权重（Omni 已融合多模态）
    weights = ModalityWeight(audio=0.33, video=0.33, behavior=0.34)

    # 计算趋势
    trend = Trend30s.stable
    last = store.latest_result.get(request.session_id)
    if last is not None:
        delta = vad.valence - last.result.vad_score.valence
        if delta > 0.08:
            trend = Trend30s.up
        elif delta < -0.08:
            trend = Trend30s.down

    # 简化事件检测（基于 VAD 分数）
    events: list[RiskEvent] = []
    if vad.valence < -0.5:
        events.append(
            RiskEvent(
                type=RiskEventType.low_mood,
                level=RiskEventLevel.warning,
                started_at=utc_now(),
                duration_ms=int(
                    (request.window.end_ts - request.window.start_ts).total_seconds()
                    * 1000
                ),
            )
        )
    if vad.arousal > 0.7 and request.behavior.error_count > 0:
        events.append(
            RiskEvent(
                type=RiskEventType.stress_spike,
                level=RiskEventLevel.warning,
                started_at=utc_now(),
                duration_ms=int(
                    (request.window.end_ts - request.window.start_ts).total_seconds()
                    * 1000
                ),
            )
        )

    result = AnalyzeWindowResponse(
        session_id=request.session_id,
        window_id=request.window.window_id,
        emotion_label=label,
        vad_score=vad,
        confidence=confidence,
        quality_flag=quality,
        modality_weight=weights,
        trend_30s=trend,
        events=events,
    )

    record = WindowResultRecord(
        session_id=request.session_id,
        window_id=request.window.window_id,
        result=result,
        created_at=utc_now(),
    )
    store.latest_result[request.session_id] = record
    store.results[request.session_id].append(record)
    return result


def get_latest_state(session_id: UUID) -> LatestStateResponse:
    if session_id not in store.sessions:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
    latest = store.latest_result.get(session_id)
    if latest is None:
        raise HTTPException(status_code=404, detail="NO_WINDOW_RESULT")
    return LatestStateResponse(
        session_id=session_id, updated_at=latest.created_at, state=latest.result
    )


def submit_feedback(session_id: UUID, request: FeedbackRequest) -> AcceptedResponse:
    if session_id not in store.sessions:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
    store.feedbacks[session_id].append(request)
    return AcceptedResponse(accepted=True, trace_id=f"fb-{uuid4()}")


def get_report(session_id: UUID) -> SessionReportResponse:
    if session_id not in store.sessions:
        raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")

    results = store.results.get(session_id, [])
    if not results:
        return SessionReportResponse(
            session_id=session_id,
            generated_at=utc_now(),
            distribution={EmotionLabel.uncertain.value: 1.0},
            key_events=[],
            quality_summary={
                "low_audio_quality_ratio": 0.0,
                "low_video_quality_ratio": 0.0,
                "behavior_missing_ratio": 0.0,
            },
            recommendation=["Collect more windows to generate stable report."],
        )

    counts: dict[str, int] = {}
    all_events = []
    low_audio = 0
    low_video = 0
    low_behavior = 0

    for rec in results:
        label = rec.result.emotion_label.value
        counts[label] = counts.get(label, 0) + 1
        all_events.extend(rec.result.events)
        if not rec.result.quality_flag.audio_ok:
            low_audio += 1
        if not rec.result.quality_flag.video_ok:
            low_video += 1
        if not rec.result.quality_flag.behavior_ok:
            low_behavior += 1

    total = len(results)
    distribution = {k: round(v / total, 4) for k, v in counts.items()}

    recommendation: list[str] = []
    if distribution.get(EmotionLabel.uncertain.value, 0) > 0.3:
        recommendation.append(
            "Improve input quality and sync before making strong decisions."
        )
    if low_audio / total > 0.3:
        recommendation.append("Audio quality is low; check microphone environment.")
    if low_video / total > 0.3:
        recommendation.append(
            "Video quality is low; improve light and face visibility."
        )

    if not recommendation:
        recommendation.append("Session quality is acceptable for monitoring use.")

    return SessionReportResponse(
        session_id=session_id,
        generated_at=utc_now(),
        distribution=distribution,
        key_events=all_events[:20],
        quality_summary={
            "low_audio_quality_ratio": round(low_audio / total, 4),
            "low_video_quality_ratio": round(low_video / total, 4),
            "behavior_missing_ratio": round(low_behavior / total, 4),
        },
        recommendation=recommendation,
    )
