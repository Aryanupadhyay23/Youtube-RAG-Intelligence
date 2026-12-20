import re

from backend.core.workflow.state import RAGState
from backend.utils.constants import MEMORY_WINDOW


# Match only standalone, short social messages. A question such as
# "hello, explain RAG" must continue through the retrieval workflow.
_SMALL_TALK_RE = re.compile(
    r"^(?:(?:hi|hello|hey)(?:\s+(?:there|everyone))?|good\s+(?:morning|afternoon|evening)|"
    r"thanks?|thank\s+you|bye|goodbye)[!.?]*$",
    re.IGNORECASE,
)


def is_small_talk(query: str) -> bool:
    """Return True only for short greetings and courtesy messages."""
    normalized = " ".join((query or "").strip().split())
    return bool(_SMALL_TALK_RE.fullmatch(normalized))


def route_after_small_talk(state: RAGState) -> str:
    """Choose the direct response path or the normal RAG workflow."""
    return "direct_answer" if is_small_talk(state.get("query", "")) else "rewrite_query"


def direct_small_talk_answer(state: RAGState) -> dict:
    """Answer social messages without invoking retrieval or an LLM."""
    query = state.get("query", "").lower()
    if "bye" in query or "goodbye" in query:
        answer = "Goodbye! Feel free to come back if you have questions about the video."
    elif "thank" in query:
        answer = "You’re welcome!"
    else:
        answer = "Hello! How can I help you with this video?"

    history = list(state.get("chat_history") or [])
    history.append({"user": state.get("query", ""), "ai": answer})
    return {"answer": answer, "chat_history": history[-MEMORY_WINDOW:]}
