"""Shared pytest fixtures for test isolation."""

import logging

import pytest
import structlog


@pytest.fixture(autouse=True)
def _reset_logging_state():
    """Reset global logging state between tests to prevent handler accumulation."""
    yield
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.WARNING)
    structlog.reset_defaults()
