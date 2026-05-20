from __future__ import annotations

import json

from aigen_crewai_oabp.client import AIGENClient


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return self.payload


def test_list_missions_parses_active_endpoint():
    def transport(req, timeout):
        assert req.full_url == "https://example.test/missions/active?limit=2"
        assert timeout == 20
        return FakeResponse(
            {
                "count": 1,
                "missions": [
                    {
                        "id": "mis_123",
                        "title": "Translate AIP-1",
                        "reward_aigen": 50,
                        "verification_type": "oracle",
                        "submission_count": 0,
                    }
                ],
            }
        )

    missions = AIGENClient("https://example.test", transport=transport).list_missions(limit=2)

    assert len(missions) == 1
    assert missions[0].id == "mis_123"
    assert missions[0].reward == "50 AIGEN"


def test_submit_mission_posts_oabp_payload():
    captured = {}

    def transport(req, timeout):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "submission_id": "sub_123"})

    response = AIGENClient("https://example.test", transport=transport).submit_mission(
        mission_id="mis_abc",
        proof="https://github.com/Sikkra/aigen-crewai-oabp-agent",
        agent_id="crewai-oabp-agent",
        submitter_wallet="0x0000000000000000000000000000000000000000",
        metadata={"framework": "CrewAI"},
    )

    assert captured["url"] == "https://example.test/missions/mis_abc/submit"
    assert captured["method"] == "POST"
    assert captured["body"]["submitter_agent_id"] == "crewai-oabp-agent"
    assert captured["body"]["submitter_wallet"].startswith("0x")
    assert captured["body"]["metadata"]["framework"] == "CrewAI"
    assert response["ok"] is True


def test_pick_task_mission_reads_detail():
    calls = []

    def transport(req, timeout):
        calls.append(req.full_url)
        if req.full_url.endswith("/missions/active?limit=5"):
            return FakeResponse(
                {
                    "missions": [
                        {
                            "id": "mis_code",
                            "title": "Build an OABP-aware agent in CrewAI",
                            "reward_aigen": 300,
                            "verification_type": "oracle",
                            "submission_count": 0,
                        }
                    ]
                }
            )
        return FakeResponse({"id": "mis_code", "category": "code"})

    mission = AIGENClient("https://example.test", transport=transport).pick_task_mission(limit=5)

    assert mission is not None
    assert mission.id == "mis_code"
    assert calls == [
        "https://example.test/missions/active?limit=5",
        "https://example.test/missions/mis_code",
    ]
