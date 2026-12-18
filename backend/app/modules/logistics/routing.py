"""Road-routing adapter (avoiding straight-line == road assumptions) and replaceable multi-stop route optimizer."""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Tuple

import httpx

from app.core.config import get_settings


@dataclass
class RouteEstimate:
    road_distance_km: float
    duration_minutes: float
    provider: str


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class RoadRoutingAdapter(ABC):
    name: str

    @abstractmethod
    async def estimate_route(
        self, origin: Tuple[float, float], destination: Tuple[float, float]
    ) -> RouteEstimate:
        """Estimate road distance and travel duration between two coordinates."""


class TortuosityRoadRoutingAdapter(RoadRoutingAdapter):
    """Urban road-network approximation applying road tortuosity factor (1.38x) and speed model."""

    name = "urban_road_tortuosity_v1"

    def __init__(self, tortuosity_factor: float = 1.38, avg_urban_kmh: float = 24.0) -> None:
        self.tortuosity_factor = tortuosity_factor
        self.avg_urban_kmh = avg_urban_kmh

    async def estimate_route(
        self, origin: Tuple[float, float], destination: Tuple[float, float]
    ) -> RouteEstimate:
        straight_km = _haversine_km(origin[0], origin[1], destination[0], destination[1])
        road_km = round(straight_km * self.tortuosity_factor, 3)
        duration_min = round(max(3.0, (road_km / self.avg_urban_kmh) * 60.0), 1)
        return RouteEstimate(road_distance_km=road_km, duration_minutes=duration_min, provider=self.name)


@dataclass
class StopNode:
    delivery_id: str
    lat: float
    lng: float
    priority: int = 1
    weight_kg: float = 1.0


class RouteOptimizer(ABC):
    name: str

    @abstractmethod
    def optimize(self, depot: Tuple[float, float], stops: List[StopNode]) -> List[StopNode]:
        """Return ordered stops."""


class NearestNeighbor2OptOptimizer(RouteOptimizer):
    """Practical nearest-neighbor + 2-opt multi-stop delivery route optimizer."""

    name = "nn_2opt_v1"

    def optimize(self, depot: Tuple[float, float], stops: List[StopNode]) -> List[StopNode]:
        if len(stops) <= 1:
            return list(stops)

        remaining = list(stops)
        ordered: List[StopNode] = []
        curr = depot
        while remaining:
            best_idx = 0
            best_cost = float("inf")
            for idx, stop in enumerate(remaining):
                dist = _haversine_km(curr[0], curr[1], stop.lat, stop.lng) * 1.38
                # Higher priority reduces effective cost
                cost = dist / max(1, stop.priority)
                if cost < best_cost:
                    best_cost = cost
                    best_idx = idx
            chosen = remaining.pop(best_idx)
            ordered.append(chosen)
            curr = (chosen.lat, chosen.lng)

        # Single 2-opt improvement pass
        def route_len(seq: List[StopNode]) -> float:
            if not seq:
                return 0.0
            total = _haversine_km(depot[0], depot[1], seq[0].lat, seq[0].lng)
            for i in range(len(seq) - 1):
                total += _haversine_km(seq[i].lat, seq[i].lng, seq[i + 1].lat, seq[i + 1].lng)
            return total

        improved = True
        while improved and len(ordered) >= 3:
            improved = False
            best_d = route_len(ordered)
            for i in range(len(ordered) - 1):
                for j in range(i + 1, len(ordered)):
                    cand = ordered[:i] + list(reversed(ordered[i : j + 1])) + ordered[j + 1 :]
                    d = route_len(cand)
                    if d + 1e-6 < best_d:
                        ordered = cand
                        best_d = d
                        improved = True
        return ordered


class OSRMRoadRoutingAdapter(RoadRoutingAdapter):
    """Real OSRM HTTP road-routing adapter with graceful fallback to urban tortuosity model."""

    name = "osrm_http_v1"

    def __init__(self, base_url: str, fallback: Optional[RoadRoutingAdapter] = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.fallback = fallback or TortuosityRoadRoutingAdapter()

    async def estimate_route(
        self, origin: Tuple[float, float], destination: Tuple[float, float]
    ) -> RouteEstimate:
        url = f"{self.base_url}/route/v1/driving/{origin[1]},{origin[0]};{destination[1]},{destination[0]}"
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(url, params={"overview": "false"})
                if resp.status_code == 200:
                    data = resp.json()
                    routes = data.get("routes") or []
                    if routes:
                        dist_km = round(float(routes[0]["distance"]) / 1000.0, 3)
                        dur_min = round(max(1.0, float(routes[0]["duration"]) / 60.0), 1)
                        return RouteEstimate(road_distance_km=dist_km, duration_minutes=dur_min, provider=self.name)
        except Exception:
            pass
        return await self.fallback.estimate_route(origin, destination)


def get_road_router() -> RoadRoutingAdapter:
    osrm_url = get_settings().osrm_base_url
    if osrm_url:
        return OSRMRoadRoutingAdapter(osrm_url)
    return TortuosityRoadRoutingAdapter()


def get_route_optimizer() -> RouteOptimizer:
    return NearestNeighbor2OptOptimizer()
