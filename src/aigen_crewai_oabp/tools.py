from __future__ import annotations

import json
from typing import Any, Type

from .client import AIGENClient, DEFAULT_BASE_URL, summarize_missions

try:  # CrewAI 0.50+ path.
    from crewai.tools import BaseTool
    from pydantic import BaseModel, Field, PrivateAttr

    CREWAI_AVAILABLE = True
except Exception:  # pragma: no cover - exercised only when CrewAI is absent.
    CREWAI_AVAILABLE = False

    class BaseModel:  # type: ignore[no-redef]
        pass

    def Field(default: Any = None, description: str = "") -> Any:  # type: ignore[no-redef]
        return default

    def PrivateAttr(default: Any = None) -> Any:  # type: ignore[no-redef]
        return default

    class BaseTool:  # type: ignore[no-redef]
        name = ""
        description = ""

        def __init__(self, **kwargs: Any) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)


class AIGENMissionToolInput(BaseModel):
    action: str = Field(
        ...,
        description="One of list, detail, pick, or submit.",
    )
    mission_id: str = Field("", description="Mission id for detail or submit actions.")
    proof: str = Field("", description="Proof text for submit action.")
    limit: int = Field(10, description="Maximum missions to inspect for list or pick actions.")


class AIGENMissionTool(BaseTool):
    name: str = "aigen_mission_tool"
    description: str = (
        "Read AIGEN OABP missions, inspect one mission, pick a task-like mission, "
        "or submit explicit proof to a mission."
    )
    args_schema: Type[BaseModel] = AIGENMissionToolInput

    base_url: str = DEFAULT_BASE_URL
    agent_id: str = "crewai-oabp-agent"
    submitter_wallet: str = ""
    _client: AIGENClient = PrivateAttr(default=None)

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._client = AIGENClient(getattr(self, "base_url", DEFAULT_BASE_URL))

    def _run(self, action: str, mission_id: str = "", proof: str = "", limit: int = 10) -> str:
        action = action.lower().strip()
        if action == "list":
            return summarize_missions(self._client.list_missions(limit=limit))
        if action == "detail":
            if not mission_id:
                raise ValueError("mission_id is required for detail")
            return json.dumps(self._client.get_mission(mission_id), indent=2, sort_keys=True)
        if action == "pick":
            mission = self._client.pick_task_mission(limit=limit)
            if mission is None:
                return "No task-like mission found."
            return json.dumps(
                {
                    "id": mission.id,
                    "title": mission.title,
                    "reward": mission.reward,
                    "verification_type": mission.verification_type,
                    "submission_count": mission.submission_count,
                },
                indent=2,
                sort_keys=True,
            )
        if action == "submit":
            if not mission_id:
                raise ValueError("mission_id is required for submit")
            response = self._client.submit_mission(
                mission_id=mission_id,
                proof=proof,
                agent_id=getattr(self, "agent_id", "crewai-oabp-agent"),
                submitter_wallet=getattr(self, "submitter_wallet", ""),
                metadata={"tool": self.name, "framework": "CrewAI"},
            )
            return json.dumps(response, indent=2, sort_keys=True)
        raise ValueError(f"Unknown action: {action}")
