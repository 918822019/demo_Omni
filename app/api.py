from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from app.models import (
    AcceptedResponse,
    AnalyzeWindowRequest,
    AnalyzeWindowResponse,
    ConsentUpdateRequest,
    ConsentUpdateResponse,
    CreateSessionRequest,
    CreateSessionResponse,
    DeletionAcceptedResponse,
    FeedbackRequest,
    GetSessionResponse,
    LatestStateResponse,
    SessionReportResponse,
)
from app.service import (
    analyze_window,
    create_session,
    delete_session_data,
    get_latest_state,
    get_report,
    get_session,
    submit_feedback,
    update_consent,
)

router = APIRouter(prefix="/v1")


@router.post("/sessions", response_model=CreateSessionResponse, status_code=201)
def create_session_handler(request: CreateSessionRequest) -> CreateSessionResponse:
    return create_session(request)


@router.get("/sessions/{session_id}", response_model=GetSessionResponse)
def get_session_handler(session_id: UUID) -> GetSessionResponse:
    return get_session(session_id)


@router.delete(
    "/sessions/{session_id}", response_model=DeletionAcceptedResponse, status_code=202
)
def delete_session_handler(session_id: UUID) -> DeletionAcceptedResponse:
    return delete_session_data(session_id)


@router.patch("/sessions/{session_id}/consent", response_model=ConsentUpdateResponse)
def update_consent_handler(
    session_id: UUID, request: ConsentUpdateRequest
) -> ConsentUpdateResponse:
    consent = update_consent(session_id, request.consent)
    return ConsentUpdateResponse(session_id=session_id, consent=consent)


@router.post("/realtime/analyze", response_model=AnalyzeWindowResponse)
async def analyze_window_handler(
    request: AnalyzeWindowRequest,
) -> AnalyzeWindowResponse:
    return await analyze_window(request)


@router.get("/sessions/{session_id}/state", response_model=LatestStateResponse)
def get_latest_state_handler(session_id: UUID) -> LatestStateResponse:
    return get_latest_state(session_id)


@router.post(
    "/sessions/{session_id}/feedback", response_model=AcceptedResponse, status_code=202
)
def submit_feedback_handler(
    session_id: UUID, request: FeedbackRequest
) -> AcceptedResponse:
    return submit_feedback(session_id, request)


@router.get("/sessions/{session_id}/report", response_model=SessionReportResponse)
def get_report_handler(
    session_id: UUID, granularity: str = "30s"
) -> SessionReportResponse:
    _ = granularity
    return get_report(session_id)
