from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from backend.application.chat_service import ChatService
from backend.core.llm import load_llm
from backend.core.workflow.graph import build_langgraph
from backend.domain.errors import error_payload
from backend.routes.chat.schemas import ChatRequest

router = APIRouter(tags=["Chat & Streaming"])


def _ensure_app_state(request: Request):
    app_state = request.app.state
    if not hasattr(app_state, "video_stores") or app_state.video_stores is None:
        from backend.core.ingestion import EphemeralVideoStoreCache

        app_state.video_stores = EphemeralVideoStoreCache()
    if not hasattr(app_state, "checkpointer") or app_state.checkpointer is None:
        from backend.core.checkpointer import get_redis_checkpointer

        app_state.checkpointer = get_redis_checkpointer()
    if not hasattr(app_state, "rag_graph") or app_state.rag_graph is None:
        app_state.rag_graph = build_langgraph(checkpointer=app_state.checkpointer)
    return app_state


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest, request: Request):
    """Stream structured chat events from the application chat service."""
    service = ChatService(_ensure_app_state(request), llm_loader=load_llm)
    try:
        session = await service.prepare(req)
    except Exception as error:
        # Keep initialization failures in the same structured SSE contract as
        # failures that occur after the stream starts.
        payload = error_payload(error)

        async def error_stream():
            yield service._sse("error", payload)

        return StreamingResponse(error_stream(), media_type="text/event-stream")

    return StreamingResponse(
        service.stream(session, req),
        media_type="text/event-stream",
        background=BackgroundTask(session.release),
    )
