"""Shared Block Kit utilities for flows/blocks."""


def blocks_to_dicts(blocks: list) -> list[dict]:
    """Convert Slack SDK block objects to dicts for API and testing."""
    return [b.to_dict() for b in blocks]
