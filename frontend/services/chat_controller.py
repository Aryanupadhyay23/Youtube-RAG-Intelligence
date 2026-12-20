from collections.abc import Callable, Iterator
from typing import Any

from frontend.services.api import initialize_video, stream_chat


def stream_with_recovery(
    *,
    video_id: str,
    chat_id: str,
    query: str,
    username: str,
    on_reinitializing: Callable[[], None] | None = None,
) -> Iterator[dict[str, Any]]:
    """Stream a chat turn and recover once if the video cache was evicted."""
    for attempt in range(2):
        encountered_eviction = False
        for event in stream_chat(
            video_id=video_id,
            chat_id=chat_id,
            query=query,
            chat_history=[],
            username=username,
        ):
            value = str(event.get("value", "")).lower()
            if event.get("type") == "error" and "not initialized" in value and attempt == 0:
                encountered_eviction = True
                break
            yield event

        if not encountered_eviction:
            return

        if on_reinitializing:
            on_reinitializing()
        try:
            initialize_video(video_id=video_id)
        except Exception as error:
            yield {"type": "error", "value": f"Re-initialization failed: {error}"}
            return
