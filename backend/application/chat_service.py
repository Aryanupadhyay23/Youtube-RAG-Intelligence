import asyncio
import json
import logging
import threading
from dataclasses import dataclass
from typing import Any, AsyncIterator

from backend.core.llm import extract_message_text, load_llm
from backend.domain.errors import ApplicationError, ErrorCode, error_payload
from backend.routes.chat.schemas import ChatRequest
from backend.services.redis import clean_username, redis_memory
from backend.utils.constants import MEMORY_WINDOW

logger = logging.getLogger(__name__)


@dataclass
class ChatSession:
    inputs: dict[str, Any]
    config: dict[str, Any]
    release: Any


class ChatService:
    """Owns chat orchestration, persistence, streaming, and cache lifetime."""

    def __init__(self, app_state: Any, *, llm_loader=load_llm):
        self.app_state = app_state
        self._llm_loader = llm_loader

    async def prepare(self, request: ChatRequest) -> ChatSession:
        stores = self.app_state.video_stores.get_and_acquire(request.video_id)
        if not stores:
            raise ApplicationError(
                ErrorCode.VIDEO_NOT_INITIALIZED,
                "Video not initialized. Call /init first.",
            )

        release_lock = threading.Lock()
        released = False

        def release() -> None:
            nonlocal released
            with release_lock:
                if released:
                    return
                released = True
            self.app_state.video_stores.release(request.video_id)

        try:
            username = clean_username(request.username)
            thread_id = f"{username}_{request.video_id}_{request.chat_id}"
            config = {
                "configurable": {
                    "thread_id": thread_id,
                    "vector_store": stores["vector_store"],
                    "bm25_retriever": stores["bm25_retriever"],
                    "llm": self._llm_loader(),
                }
            }
            existing = await asyncio.to_thread(self.app_state.checkpointer.get_tuple, config)
            inputs = {
                "query": request.query,
                "video_id": request.video_id,
                "retrieval_attempt": 0,
                "retrieved_documents": [],
                "retrieval_score": "",
                "context": "",
                "answer": "",
            }
            if not existing:
                inputs["chat_history"] = [turn.model_dump() for turn in request.chat_history] or (
                    await asyncio.to_thread(
                        redis_memory.get_messages,
                        request.chat_id,
                        limit=MEMORY_WINDOW,
                        video_id=request.video_id,
                        username=username,
                    )
                    if request.chat_id
                    else []
                )
            return ChatSession(inputs=inputs, config=config, release=release)
        except Exception:
            release()
            raise

    async def stream(self, session: ChatSession, request: ChatRequest) -> AsyncIterator[str]:
        full_answer = ""
        try:
            async for event in self.app_state.rag_graph.astream_events(
                session.inputs, config=session.config, version="v1"
            ):
                kind = event["event"]
                name = event["name"]
                if kind == "on_chain_start" and name in {
                    "rewrite_query", "hybrid_retrieve", "evaluate_retrieval", "correct_query",
                    "web_search", "generate_answer", "direct_answer",
                    "validate_answer",
                }:
                    yield self._sse("workflow_status", {"node": name, "message": f"Starting node: {name}"})
                elif kind == "on_chain_end" and name == "direct_answer":
                    answer = event.get("data", {}).get("output", {}).get("answer", "")
                    if answer:
                        full_answer += answer
                        yield self._sse("token", {"content": answer})
                elif kind == "on_chat_model_stream":
                    node = event.get("metadata", {}).get("langgraph_node")
                    if node and node != "generate_answer":
                        continue
                    chunk = extract_message_text(event["data"]["chunk"].content)
                    if chunk:
                        full_answer += chunk
                        yield self._sse("token", {"content": chunk})

            if full_answer:
                try:
                    await asyncio.to_thread(
                        redis_memory.append_turn,
                        video_id=request.video_id,
                        chat_id=request.chat_id,
                        user_query=request.query,
                        ai_response=full_answer,
                        username=request.username,
                    )
                except Exception:
                    logger.exception("Failed to persist chat turn")
            yield self._sse("completed", {"has_answer": bool(full_answer)})
        except Exception as error:
            logger.exception("Chat workflow failed")
            yield self._sse("error", error_payload(error))
        finally:
            session.release()

    @staticmethod
    def _sse(event_type: str, data: dict[str, Any]) -> str:
        return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
