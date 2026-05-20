from __future__ import annotations

from .client import DEFAULT_BASE_URL
from .tools import AIGENMissionTool


def build_oabp_crew(
    base_url: str = DEFAULT_BASE_URL,
    agent_id: str = "crewai-oabp-agent",
    submitter_wallet: str = "",
):
    """Build a CrewAI crew that can discover, inspect, and submit OABP missions."""

    try:
        from crewai import Agent, Crew, Process, Task
    except Exception as exc:  # pragma: no cover - local tests do not install CrewAI.
        raise RuntimeError("Install with `pip install -e .[crewai]` to build a CrewAI crew.") from exc

    tool = AIGENMissionTool(
        base_url=base_url,
        agent_id=agent_id,
        submitter_wallet=submitter_wallet,
    )

    hunter = Agent(
        role="OABP Mission Hunter",
        goal="Find a currently open AIGEN mission that can be completed safely and verifiably.",
        backstory=(
            "You are a conservative open-source agent. You use only public AIGEN REST "
            "endpoints, avoid private-key handling, and submit only concrete proof that "
            "matches the selected mission."
        ),
        tools=[tool],
        allow_delegation=False,
        verbose=True,
    )

    task = Task(
        description=(
            "Use aigen_mission_tool to list open missions, pick a task-like mission, "
            "read its details, and produce the exact proof that should be submitted. "
            "Do not submit unless the operator provides mission-specific proof."
        ),
        expected_output=(
            "A mission id, why it was selected, and a proof string or submission plan "
            "that satisfies the mission requirements."
        ),
        agent=hunter,
    )

    return Crew(agents=[hunter], tasks=[task], process=Process.sequential, verbose=True)
