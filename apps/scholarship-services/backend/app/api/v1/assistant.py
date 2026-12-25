"""Conversational Scholarship Assistant API endpoints (Phase C6 Option A)."""

from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.repositories.eligibility_repository import ScholarshipEligibilityRepository
from app.repositories.retrieval_repository import ScholarshipRetrievalRepository
from app.repositories.scholarship_repository import ScholarshipDiscoveryRepository
from app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantConversationDetailResponse,
    AssistantConversationListResponse,
)
from app.services.assistant.conversation_manager import ConversationManager
from app.services.assistant.handlers import AssistantToolHandlers
from app.services.assistant.llm_provider import build_llm_provider
from app.services.assistant.session import (
    SlidingWindowRateLimiter,
    attach_session_cookies_and_csrf,
    require_existing_session,
    resolve_or_mint_session,
    validate_origin_and_csrf,
)
from app.services.assistant_service import ScholarshipAssistantService
from app.services.discovery_service import ScholarshipDiscoveryService
from app.services.document_service import DocumentGuidanceService
from app.services.eligibility_service import EligibilityEvaluationService
from app.services.retrieval.embeddings import build_embedding_provider
from app.services.retrieval_service import HybridRetrievalService

router = APIRouter(prefix="/assistant", tags=["assistant"])


@lru_cache
def get_assistant_rate_limiter() -> SlidingWindowRateLimiter:
    settings = get_settings()
    return SlidingWindowRateLimiter(
        max_requests=settings.scholarships_assistant_rate_limit_per_minute,
        window_seconds=60.0,
    )


def get_assistant_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ScholarshipAssistantService:
    discovery_repo = ScholarshipDiscoveryRepository(session)
    eligibility_repo = ScholarshipEligibilityRepository(session)
    retrieval_repo = ScholarshipRetrievalRepository(session)

    handlers = AssistantToolHandlers(
        discovery_service=ScholarshipDiscoveryService(discovery_repo),
        retrieval_service=HybridRetrievalService(
            repository=retrieval_repo,
            embedding_provider=build_embedding_provider(settings),
            rrf_k=settings.scholarships_rrf_k,
        ),
        eligibility_service=EligibilityEvaluationService(eligibility_repo),
        document_service=DocumentGuidanceService(discovery_repo),
        rrf_k=settings.scholarships_rrf_k,
    )
    conv_manager = ConversationManager(
        session,
        ttl_days=settings.scholarships_assistant_conversation_ttl_days,
        max_history_turns=settings.scholarships_assistant_max_history_turns,
    )
    return ScholarshipAssistantService(
        conversation_manager=conv_manager,
        handlers=handlers,
        llm_provider=build_llm_provider(settings),
    )


@router.post(
    "/chat",
    response_model=AssistantChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a message to the grounded Scholarship Assistant",
    description=(
        "Scopes anonymous conversation state via an HttpOnly session cookie (NOT user "
        "authentication). Uses Phase C5 retrieval and deterministic C1/C3/C4 services. "
        "Defaults to deterministic grounded responses when `SCHOLARSHIPS_LLM_PROVIDER=none`."
    ),
)
async def chat_with_assistant(
    request: Request,
    response: Response,
    payload: AssistantChatRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    service: Annotated[ScholarshipAssistantService, Depends(get_assistant_service)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_assistant_rate_limiter)],
) -> AssistantChatResponse:
    raw_token, owner_hash, is_new = resolve_or_mint_session(request, settings)
    client_host = request.client.host if request.client else None
    limiter.check_client_and_session(client_host=client_host, owner_hash=owner_hash, scope="chat")

    result = await service.chat(owner_session_hash=owner_hash, request=payload)
    await session.commit()
    attach_session_cookies_and_csrf(
        response,
        raw_token=raw_token,
        settings=settings,
        set_session_cookie=is_new,
    )
    return result


@router.get(
    "/conversations",
    response_model=AssistantConversationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List active conversations owned by the current anonymous session",
)
async def list_assistant_conversations(
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    service: Annotated[ScholarshipAssistantService, Depends(get_assistant_service)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_assistant_rate_limiter)],
) -> AssistantConversationListResponse:
    raw_token, owner_hash = require_existing_session(request, settings)
    limiter.check_client_and_session(
        client_host=request.client.host if request.client else None,
        owner_hash=owner_hash,
        scope="read",
    )
    attach_session_cookies_and_csrf(
        response,
        raw_token=raw_token,
        settings=settings,
        set_session_cookie=False,
    )
    return await service.list_conversations(owner_session_hash=owner_hash)


@router.get(
    "/conversations/{conversation_id}",
    response_model=AssistantConversationDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a single conversation owned by the current anonymous session",
)
async def get_assistant_conversation(
    conversation_id: Annotated[
        str, Path(min_length=6, max_length=64, pattern=r"^conv_[A-Za-z0-9_-]+$")
    ],
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    service: Annotated[ScholarshipAssistantService, Depends(get_assistant_service)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_assistant_rate_limiter)],
) -> AssistantConversationDetailResponse:
    raw_token, owner_hash = require_existing_session(request, settings)
    limiter.check_client_and_session(
        client_host=request.client.host if request.client else None,
        owner_hash=owner_hash,
        scope="read",
    )
    attach_session_cookies_and_csrf(
        response,
        raw_token=raw_token,
        settings=settings,
        set_session_cookie=False,
    )
    return await service.get_conversation(
        owner_session_hash=owner_hash,
        conversation_id=conversation_id,
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned conversation (CSRF and Origin protected)",
)
async def delete_assistant_conversation(
    conversation_id: Annotated[
        str, Path(min_length=6, max_length=64, pattern=r"^conv_[A-Za-z0-9_-]+$")
    ],
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    service: Annotated[ScholarshipAssistantService, Depends(get_assistant_service)],
    limiter: Annotated[SlidingWindowRateLimiter, Depends(get_assistant_rate_limiter)],
) -> Response:
    raw_token, owner_hash = require_existing_session(request, settings)
    limiter.check_client_and_session(
        client_host=request.client.host if request.client else None,
        owner_hash=owner_hash,
        scope="delete",
    )
    validate_origin_and_csrf(request, raw_token=raw_token, settings=settings)
    await service.delete_conversation(
        owner_session_hash=owner_hash,
        conversation_id=conversation_id,
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
