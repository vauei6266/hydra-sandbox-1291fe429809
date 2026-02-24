"""
Basic tests for the agent.

These tests verify the agent modules can be imported.
Add more comprehensive tests based on your specific tools and functionality.
"""
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestImports:
    """Test that core modules can be imported."""

    def test_import_prompts(self):
        """Test that prompts module can be imported."""
        from prompts import SYSTEM_PROMPT
        assert SYSTEM_PROMPT is not None
        assert len(SYSTEM_PROMPT) > 0

    def test_import_model(self):
        """Test that model module can be imported."""
        import model
        assert hasattr(model, 'load_model')

    def test_import_tools(self):
        """Test that tools module can be imported."""
        from tools import __all__
        assert isinstance(__all__, list)

    def test_import_mcp_client(self):
        """Test that mcp_client module can be imported."""
        from mcp_client import __all__
        assert isinstance(__all__, list)
