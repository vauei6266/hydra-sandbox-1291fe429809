"""Tests for tools/agentcore/memory.py (Story 5.6)."""

from unittest.mock import patch

from tools.agentcore.memory import (
    clear_session_memory,
    get_session_memory,
    put_session_memory,
)


class TestMemoryFallback:
    """Test in-memory fallback when AgentCore not configured."""

    @patch.dict("os.environ", {"AGENTCORE_MEMORY_ID": "", "SESSION_CACHE_ENABLED": ""}, clear=False)
    def test_put_get_roundtrip_in_memory(self):
        """Put and get session state uses in-memory fallback when memory_id unset."""
        put_session_memory("actor1", "session1", {"key": "value"})
        result = get_session_memory("actor1", "session1")
        assert result == {"key": "value"}

    @patch.dict("os.environ", {"AGENTCORE_MEMORY_ID": "", "SESSION_CACHE_ENABLED": ""}, clear=False)
    def test_clear_removes_state(self):
        """clear_session_memory removes in-memory state."""
        put_session_memory("actor1", "session1", {"x": 1})
        clear_session_memory("actor1", "session1")
        assert get_session_memory("actor1", "session1") is None

    @patch.dict("os.environ", {"SESSION_CACHE_ENABLED": "1"}, clear=False)
    def test_session_cache_enabled_uses_fallback(self):
        """SESSION_CACHE_ENABLED=1 forces in-memory fallback."""
        put_session_memory("a", "s", {"v": 1})
        assert get_session_memory("a", "s") == {"v": 1}


class TestMemoryAgentCoreMock:
    """Test AgentCore path with mocked API."""

    @patch("tools.agentcore.memory._use_agentcore", return_value=True)
    @patch("tools.agentcore.memory._put_agentcore")
    @patch("tools.agentcore.memory._get_agentcore", return_value={"stored": "data"})
    def test_put_calls_agentcore_when_configured(self, mock_get, mock_put, mock_use):
        """When AgentCore configured, put delegates to _put_agentcore."""
        put_session_memory("actor1", "session1", {"key": "value"})
        mock_put.assert_called_once()
        call_args = mock_put.call_args
        assert call_args[0][0] == "actor1"
        assert call_args[0][1] == "session1"
        assert call_args[0][2] == {"key": "value"}

    @patch("tools.agentcore.memory._use_agentcore", return_value=True)
    @patch("tools.agentcore.memory._get_agentcore", return_value={"from_agentcore": True})
    def test_get_returns_agentcore_data(self, mock_get, mock_use):
        """When AgentCore configured, get returns _get_agentcore result."""
        result = get_session_memory("actor1", "session1")
        assert result == {"from_agentcore": True}
        mock_get.assert_called_once_with("actor1", "session1")

    @patch("tools.agentcore.memory._use_agentcore", return_value=True)
    @patch("tools.agentcore.memory._put_agentcore", side_effect=Exception("API error"))
    @patch("tools.agentcore.memory._get_agentcore", side_effect=Exception("API error"))
    def test_put_fallback_on_agentcore_error(self, mock_get, mock_put, mock_use):
        """When AgentCore put fails, fallback to in-memory; get returns fallback on error."""
        put_session_memory("actor1", "session1", {"fallback": True})
        # Put stored in _in_memory_fallback; get fails AgentCore, returns fallback
        result = get_session_memory("actor1", "session1")
        assert result == {"fallback": True}

    @patch("tools.agentcore.memory._use_agentcore", return_value=True)
    @patch("tools.agentcore.memory._put_agentcore")
    @patch("tools.agentcore.memory._get_agentcore")
    def test_clear_with_agentcore_writes_sentinel_and_get_returns_none(self, mock_get, mock_put, mock_use):
        """When AgentCore configured, clear writes sentinel; next get returns None."""
        put_session_memory("actor1", "session1", {"key": "value"})
        mock_put.assert_called()
        mock_get.return_value = {"__cleared__": True}
        clear_session_memory("actor1", "session1")
        # clear should have called _put_agentcore with cleared sentinel
        sentinel_calls = [c for c in mock_put.call_args_list if c[0][2].get("__cleared__")]
        assert len(sentinel_calls) >= 1
        result = get_session_memory("actor1", "session1")
        assert result is None
