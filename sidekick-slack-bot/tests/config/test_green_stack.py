"""Tests for config/green_stack.py (Story 5.2).

Note: Tests use importlib.reload to pick up patched env. Run in default order; avoid -x/--lf
or parallel execution which may cause module reference staleness.
"""

import json
from unittest.mock import patch


class TestGreenStackEnvVars:
    """Test GREEN_STACK and KB_REFERENCES load from env vars."""

    def test_green_stack_loads_from_env_vars_per_key(self):
        """GREEN_STACK loads from GREEN_STACK_* env vars when set."""
        with (
            patch.dict(
                "os.environ",
                {
                    "GREEN_STACK_GREEN_STACK": "https://kb.example.com/green-stack",
                    "GREEN_STACK_VIEW_STANDARDS": "https://kb.example.com/standards",
                },
                clear=False,
            ),
            patch("config.green_stack.load_dotenv"),
        ):
            # Reload module to pick up env
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.GREEN_STACK == {
                "Green stack": "https://kb.example.com/green-stack",
                "View standards": "https://kb.example.com/standards",
            }

    def test_green_stack_loads_from_json_env(self):
        """GREEN_STACK loads from GREEN_STACK_JSON when set."""
        env_val = json.dumps({"Green stack": "https://prod/green", "View standards": "https://prod/standards"})
        with (
            patch.dict("os.environ", {"GREEN_STACK_JSON": env_val}, clear=False),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.GREEN_STACK == {
                "Green stack": "https://prod/green",
                "View standards": "https://prod/standards",
            }

    def test_kb_references_loads_from_comma_separated_env(self):
        """KB_REFERENCES loads from comma-separated KB_REFERENCES env."""
        with (
            patch.dict(
                "os.environ",
                {"KB_REFERENCES": "https://kb.example.com/doc1,https://kb.example.com/doc2"},
                clear=False,
            ),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.KB_REFERENCES == [
                "https://kb.example.com/doc1",
                "https://kb.example.com/doc2",
            ]

    def test_kb_references_loads_from_json_env(self):
        """KB_REFERENCES loads from JSON list when KB_REFERENCES_JSON set."""
        env_val = json.dumps(["https://kb.example.com/a", "https://kb.example.com/b"])
        with (
            patch.dict("os.environ", {"KB_REFERENCES_JSON": env_val}, clear=False),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.KB_REFERENCES == ["https://kb.example.com/a", "https://kb.example.com/b"]

    def test_fallback_to_defaults_when_env_unset(self):
        """When env vars unset, GREEN_STACK and KB_REFERENCES use defaults."""
        # Clear green_stack/kb env vars so we get fallback defaults
        clear_vars = {
            "GREEN_STACK_JSON": "",
            "GREEN_STACK_GREEN_STACK": "",
            "GREEN_STACK_VIEW_STANDARDS": "",
            "KB_REFERENCES": "",
            "KB_REFERENCES_JSON": "",
        }
        with (
            patch.dict("os.environ", clear_vars, clear=False),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.GREEN_STACK == {
                "Green stack": "https://example.com/kb/green-stack",
                "View standards": "https://example.com/kb/standards",
            }
            assert gs.KB_REFERENCES == []

    def test_green_stack_remains_dict_str_str(self):
        """GREEN_STACK remains dict[str, str] for build_approval_notification_blocks."""
        with (
            patch.dict(
                "os.environ",
                {"GREEN_STACK_GREEN_STACK": "https://kb.example.com/green"},
                clear=False,
            ),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert isinstance(gs.GREEN_STACK, dict)
            for k, v in gs.GREEN_STACK.items():
                assert isinstance(k, str)
                assert isinstance(v, str)

    def test_kb_references_remains_list_str(self):
        """KB_REFERENCES remains list[str] for status_notify."""
        with (
            patch.dict("os.environ", {"KB_REFERENCES": "https://kb.example.com/doc1"}, clear=False),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert isinstance(gs.KB_REFERENCES, list)
            for item in gs.KB_REFERENCES:
                assert isinstance(item, str)

    def test_malformed_green_stack_json_falls_back_to_defaults(self):
        """Invalid GREEN_STACK_JSON falls back to per-key env or defaults."""
        with (
            patch.dict("os.environ", {"GREEN_STACK_JSON": "not valid json {["}, clear=False),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.GREEN_STACK == {
                "Green stack": "https://example.com/kb/green-stack",
                "View standards": "https://example.com/kb/standards",
            }

    def test_malformed_kb_references_json_falls_back_to_defaults(self):
        """Invalid KB_REFERENCES_JSON falls back to defaults."""
        with (
            patch.dict("os.environ", {"KB_REFERENCES": "", "KB_REFERENCES_JSON": "not valid ]"}, clear=False),
            patch("config.green_stack.load_dotenv"),
        ):
            import importlib
            import config.green_stack as gs

            importlib.reload(gs)
            assert gs.KB_REFERENCES == []
