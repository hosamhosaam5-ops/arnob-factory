from __future__ import annotations

from copy import deepcopy
from typing import Any


def validate_unique_episode_ids(queue: dict[str, Any]) -> list[str]:
    episodes = queue.get("episodes", [])
    ids = [
        item.get("episodeId")
        for item in episodes
        if isinstance(item, dict)
    ]
    if len(ids) != len(set(ids)):
        return ["QUEUE_EPISODE_NOT_UNIQUE"]
    return []


def supersede_and_enqueue(
    queue: dict[str, Any],
    *,
    old_episode_id: str,
    new_episode: dict[str, Any],
) -> dict[str, Any]:
    result = deepcopy(queue)
    if validate_unique_episode_ids(result):
        raise ValueError("QUEUE_EPISODE_NOT_UNIQUE")
    new_id = new_episode.get("episodeId")
    if not isinstance(new_id, str) or not new_id:
        raise ValueError("QUEUE_EPISODE_ID_INVALID")
    if any(
        item.get("episodeId") == new_id
        for item in result.get("episodes", [])
        if isinstance(item, dict)
    ):
        raise ValueError("QUEUE_EPISODE_NOT_UNIQUE")
    old_rows = [
        item for item in result.get("episodes", [])
        if isinstance(item, dict) and item.get("episodeId") == old_episode_id
    ]
    if len(old_rows) != 1:
        raise ValueError("QUEUE_SUPERSEDED_SOURCE_NOT_UNIQUE")
    old_rows[0]["status"] = "superseded"
    old_rows[0]["supersededByEpisodeId"] = new_id
    allowed_states = result.setdefault("allowedStates", [])
    if "superseded" not in allowed_states:
        allowed_states.append("superseded")
    result.setdefault("episodes", []).append(deepcopy(new_episode))
    if validate_unique_episode_ids(result):
        raise ValueError("QUEUE_EPISODE_NOT_UNIQUE")
    return result
