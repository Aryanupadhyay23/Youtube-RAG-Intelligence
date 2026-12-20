from typing import Literal, TypedDict


class ChatTurn(TypedDict):
    user: str
    ai: str


RetrievalGrade = Literal["", "GOOD", "POOR"]
RetrievalSource = Literal["", "transcript", "web"]


class RAGState(TypedDict, total=False):
    """LangGraph CRAG Agent State schema across conversation turns."""

    query: str
    rewritten_query: str
    chat_history: list[ChatTurn]
    retrieved_documents: list
    retrieval_score: RetrievalGrade
    retrieval_attempt: int
    retrieval_source: RetrievalSource
    intent: Literal["small_talk", "video_question", "unsupported"]
    context: str
    answer: str
    video_id: str
    error_code: str
