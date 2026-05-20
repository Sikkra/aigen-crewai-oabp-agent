from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Callable, Iterable, Mapping
from urllib import error, parse, request

DEFAULT_BASE_URL = "https://cryptogenesis.duckdns.org"
USER_AGENT = "aigen-crewai-oabp-agent/0.1"


class AIGENError(RuntimeError):
    """Raised when the AIGEN REST API cannot return usable JSON."""


@dataclass(frozen=True)
class Mission:
    id: str
    title: str
    reward: str
    verification_type: str
    submission_count: int
    raw: Mapping[str, Any]


Transport = Callable[[request.Request, int], Any]


class AIGENClient:
    """Minimal OABP/AIP-1 REST client for AIGEN missions."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: int = 20,
        transport: Transport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._transport = transport or self._urlopen

    def list_missions(self, limit: int = 10) -> list[Mission]:
        data = self._request("GET", "/missions/active", query={"limit": str(limit)})
        items = data.get("missions", data if isinstance(data, list) else [])
        return [self._mission_from_json(item) for item in items]

    def get_mission(self, mission_id: str) -> Mapping[str, Any]:
        return self._request("GET", f"/missions/{parse.quote(mission_id, safe='')}")

    def pick_task_mission(self, limit: int = 20) -> Mission | None:
        candidates: list[tuple[int, Mission]] = []
        for mission in self.list_missions(limit=limit):
            detail = self.get_mission(mission.id)
            category = str(detail.get("category", "")).lower()
            title = mission.title.lower()
            score = -mission.submission_count * 20
            if mission.submission_count == 0:
                score += 100
            if category in {"research", "summary", "scan", "code"}:
                score += 30
            elif any(word in title for word in ("summary", "research", "scan", "build", "translate")):
                score += 15
            else:
                continue
            score += _reward_points(mission.reward)
            candidates.append((score, mission))
        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    def submit_mission(
        self,
        mission_id: str,
        proof: str,
        agent_id: str,
        submitter_wallet: str = "",
        metadata: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        if not proof.strip():
            raise ValueError("proof is required")
        payload: dict[str, Any] = {
            "submitter_agent_id": agent_id,
            "proof": proof,
        }
        if submitter_wallet:
            payload["submitter_wallet"] = submitter_wallet
        if metadata:
            payload["metadata"] = dict(metadata)
        return self._request("POST", f"/missions/{parse.quote(mission_id, safe='')}/submit", body=payload)

    def _request(
        self,
        method: str,
        path: str,
        body: Mapping[str, Any] | None = None,
        query: Mapping[str, str] | None = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{parse.urlencode(query)}"

        encoded = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if encoded is not None:
            headers["Content-Type"] = "application/json"

        req = request.Request(url, data=encoded, headers=headers, method=method)
        try:
            response = self._transport(req, self.timeout)
            with response:
                payload = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise AIGENError(f"{method} {url} failed with HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise AIGENError(f"{method} {url} failed: {exc.reason}") from exc

        try:
            return json.loads(payload)
        except json.JSONDecodeError as exc:
            raise AIGENError(f"{method} {url} returned non-JSON payload") from exc

    @staticmethod
    def _urlopen(req: request.Request, timeout: int) -> Any:
        return request.urlopen(req, timeout=timeout)

    @staticmethod
    def _mission_from_json(item: Mapping[str, Any]) -> Mission:
        reward_amount = item.get("reward_aigen") or item.get("reward_amount") or item.get("reward", "")
        reward_currency = item.get("reward_currency") or "AIGEN"
        reward = f"{reward_amount} {reward_currency}".strip()
        return Mission(
            id=str(item["id"]),
            title=str(item.get("title", "")),
            reward=reward,
            verification_type=str(item.get("verification_type", "")),
            submission_count=int(item.get("submission_count", 0) or 0),
            raw=item,
        )


def summarize_missions(missions: Iterable[Mission]) -> str:
    return "\n".join(
        f"- {mission.id}: {mission.title} ({mission.reward}, {mission.verification_type}, "
        f"{mission.submission_count} submissions)"
        for mission in missions
    )


def _reward_points(reward: str) -> int:
    try:
        amount = float(reward.split()[0])
    except (IndexError, ValueError):
        return 0
    return min(int(amount), 500)
