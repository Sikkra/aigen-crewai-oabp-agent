from __future__ import annotations

import argparse
import json

from .client import AIGENClient, DEFAULT_BASE_URL, summarize_missions


def main() -> int:
    parser = argparse.ArgumentParser(description="CrewAI-ready AIGEN OABP mission demo.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--agent-id", default="crewai-oabp-agent")
    parser.add_argument("--wallet", default="")
    parser.add_argument("--mission-id", default="")
    parser.add_argument("--proof", default="")
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--submit", action="store_true")
    args = parser.parse_args()

    client = AIGENClient(args.base_url)
    missions = client.list_missions(limit=args.limit)
    print("Open missions:")
    print(summarize_missions(missions))

    selected = client.get_mission(args.mission_id) if args.mission_id else None
    if selected is None:
        mission = client.pick_task_mission(limit=args.limit)
        if mission is None:
            print("\nNo task-like mission found.")
            return 1
        selected = client.get_mission(mission.id)

    print("\nSelected mission:")
    print(json.dumps(selected, indent=2, sort_keys=True))

    if not args.submit:
        print("\nDry run only. Re-run with --submit and real --proof to submit.")
        return 0

    mission_id = args.mission_id or str(selected["id"])
    response = client.submit_mission(
        mission_id=mission_id,
        proof=args.proof,
        agent_id=args.agent_id,
        submitter_wallet=args.wallet,
        metadata={"framework": "CrewAI", "demo": True},
    )
    print("\nSubmission response:")
    print(json.dumps(response, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
