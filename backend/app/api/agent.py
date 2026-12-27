import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from starlette.requests import Request

from ..core.database import get_database
from ..schemas.agent import AgentChatRequest, AgentChatResponse
from .auth import get_current_user
from ..services.agent import GenieAgent


router = APIRouter(prefix="/api/agent", tags=["agent"])
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=AgentChatResponse)
async def chat(
    payload: AgentChatRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    authorization = request.headers.get("authorization", "")
    token = authorization.split(" ", 1)[1].strip() if authorization.lower().startswith("bearer ") else ""
    agent = GenieAgent(get_database(), token, current_user)
    try:
        result = await agent.respond(payload.message, payload.conversation_id)
    except Exception as exc:
        logger.exception("Agent chat request failed")
        raise HTTPException(
            status_code=503,
            detail="Genie is temporarily unavailable. Please try again.",
        ) from exc
    return AgentChatResponse.model_validate(result)


@router.post("/chat/stream")
async def chat_stream(
    payload: AgentChatRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    authorization = request.headers.get("authorization", "")
    token = authorization.split(" ", 1)[1].strip() if authorization.lower().startswith("bearer ") else ""

    async def events():
        yield "event: tool_start\ndata: {\"status\":\"started\"}\n\n"
        try:
            agent = GenieAgent(get_database(), token, current_user)
            result = await agent.respond(payload.message, payload.conversation_id)
        except Exception:
            logger.exception("Agent SSE request failed")
            yield "event: error\ndata: {\"detail\":\"Genie is temporarily unavailable. Please try again.\"}\n\n"
            return
        yield f"event: final\ndata: {json.dumps(result, default=str)}\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
