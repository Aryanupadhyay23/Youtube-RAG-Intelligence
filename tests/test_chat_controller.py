import unittest
from unittest.mock import patch

from frontend.services.chat_controller import stream_with_recovery


class TestChatController(unittest.TestCase):
    @patch("frontend.services.chat_controller.initialize_video")
    @patch("frontend.services.chat_controller.stream_chat")
    def test_reinitializes_once_after_cache_eviction(self, stream_chat, initialize_video):
        stream_chat.side_effect = [
            iter([{"type": "error", "value": "Video not initialized"}]),
            iter([{"type": "token", "value": "ok"}]),
        ]

        events = list(
            stream_with_recovery(
                video_id="video",
                chat_id="chat-1",
                query="hello",
                username="default",
            )
        )

        self.assertEqual(events, [{"type": "token", "value": "ok"}])
        initialize_video.assert_called_once_with(video_id="video")
