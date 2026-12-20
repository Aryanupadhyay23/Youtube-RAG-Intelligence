# YouTube RAG Intelligence Architecture

## Runtime flow

```text
Streamlit UI → FastAPI route → ChatService → LangGraph workflow
                                      ├─ small-talk gate
                                      ├─ query rewrite
                                      ├─ hybrid retrieval
                                      ├─ relevance evaluation
                                      ├─ corrective retry / web fallback
                                      └─ answer validation
```

## Boundaries

- Routes handle HTTP validation and response construction.
- Application services own request orchestration, cache lifetime, persistence, and streaming.
- Workflow nodes perform one reasoning or retrieval step and return partial state updates.
- Infrastructure adapters own Gemini, Qdrant, Redis, YouTube, and Tavily integrations.
- Frontend components render state; `frontend/services/chat_controller.py` owns chat retry behavior.

## Chat stream contract

The backend emits structured SSE events:

- `workflow_status`: node and human-readable progress message
- `token`: streamed answer content
- `completed`: whether an answer was produced
- `error`: stable error code and user-safe message

The frontend parser accepts both the structured format and the previous event names for compatibility.

## Persistence isolation

Chat keys are scoped by username, video ID, and chat ID. LangGraph checkpoints continue to use a thread ID containing the same scope. Legacy unscoped reads remain available for compatibility, while new application paths always use scoped reads.

## Testing

The test suite covers small-talk bypass, retrieval failure recovery, web fallback, answer validation, chat cache release, frontend stream recovery, Redis fallback behavior, and scoped memory isolation.
