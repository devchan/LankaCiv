"""Equal-area map projection and pointy-top odd-r hex grid for Sri Lanka.

Mirrors usaciv's pipeline/core/geo.py and pipeline/core/hexgrid.py (and web/js/hex.js)
using Albers Equal-Area Conic centered on Sri Lanka (lat0=7.8731, lon0=80.7718).
Coordinates are in map km with origin top-left and y pointing down.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

R_EARTH_KM = 6371.0088
SQRT3 = math.sqrt(3)

# Neighbour offsets in direction order E, SE, SW, W, NW, NE (y down).
_NEIGHBOURS = (
    ((1, 0), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1)),  # even rows
    ((1, 0), (1, 1), (0, 1), (-1, 0), (0, -1), (1, -1)),  # odd rows
)


class AlbersLKA:
    """Albers equal-area conic tuned for Sri Lanka."""

    def __init__(self, lat1: float = 6.5, lat2: float = 9.2, lat0: float = 7.8731, lon0: float = 80.7718):
        self.lat1 = lat1
        self.lat2 = lat2
        self.lat0 = lat0
        self.lon0_deg = lon0
        p1, p2, p0 = map(math.radians, (lat1, lat2, lat0))
        self.lon0 = math.radians(lon0)
        self.n = (math.sin(p1) + math.sin(p2)) / 2
        self.c = math.cos(p1) ** 2 + 2 * self.n * math.sin(p1)
        self.rho0 = R_EARTH_KM * math.sqrt(self.c - 2 * self.n * math.sin(p0)) / self.n

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        rho = R_EARTH_KM * math.sqrt(self.c - 2 * self.n * math.sin(math.radians(lat))) / self.n
        theta = self.n * (math.radians(lon) - self.lon0)
        return rho * math.sin(theta), self.rho0 - rho * math.cos(theta)

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        dy = self.rho0 - y
        rho = math.hypot(x, dy)
        theta = math.atan2(x, dy)
        s = (self.c - (rho * self.n / R_EARTH_KM) ** 2) / (2 * self.n)
        return math.degrees(self.lon0 + theta / self.n), math.degrees(math.asin(max(-1.0, min(1.0, s))))


@dataclass
class MapProjection:
    """(lon, lat) -> map km (origin top-left, y down)."""

    min_x: float
    max_y: float
    margin: float

    def __post_init__(self) -> None:
        self._albers = AlbersLKA()

    def __call__(self, lon: float, lat: float) -> tuple[float, float]:
        x, y = self._albers(lon, lat)
        return x - self.min_x + self.margin, self.max_y - y + self.margin

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        return self._albers.inverse(x + self.min_x - self.margin, self.max_y + self.margin - y)

    def to_dict(self) -> dict:
        return {
            "lat1": self._albers.lat1,
            "lat2": self._albers.lat2,
            "lat0": self._albers.lat0,
            "lon0": self._albers.lon0_deg,
            "min_x": round(self.min_x, 4),
            "max_y": round(self.max_y, 4),
            "margin": round(self.margin, 4),
        }


@dataclass(frozen=True)
class HexGrid:
    radius: float
    cols: int
    rows: int

    @classmethod
    def covering(cls, width: float, height: float, radius: float) -> "HexGrid":
        return cls(radius, math.ceil(width / (SQRT3 * radius)) + 1, math.ceil(height / (1.5 * radius)) + 1)

    @property
    def size(self) -> int:
        return self.cols * self.rows

    def index(self, col: int, row: int) -> int:
        return row * self.cols + col

    def col_row(self, index: int) -> tuple[int, int]:
        return index % self.cols, index // self.cols

    def center(self, col: int, row: int) -> tuple[float, float]:
        return SQRT3 * self.radius * (col + 0.5 * (row & 1)), 1.5 * self.radius * row

    def center_idx(self, index: int) -> tuple[float, float]:
        col, row = self.col_row(index)
        return self.center(col, row)

    def cell_at(self, x: float, y: float) -> int:
        q = (SQRT3 / 3 * x - y / 3) / self.radius
        r = (2 / 3 * y) / self.radius
        cx, cz = q, r
        cy = -cx - cz
        rx, ry, rz = math.floor(cx + 0.5), math.floor(cy + 0.5), math.floor(cz + 0.5)
        dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
        if dx > dy and dx > dz:
            rx = -ry - rz
        elif dy <= dz:
            rz = -rx - ry
        row = rz
        col = rx + (row - (row & 1)) // 2
        if 0 <= col < self.cols and 0 <= row < self.rows:
            return self.index(col, row)
        return -1

    def neighbours(self, index: int) -> list[int]:
        col, row = self.col_row(index)
        out = []
        for dc, dr in _NEIGHBOURS[row & 1]:
            c, r = col + dc, row + dr
            if 0 <= c < self.cols and 0 <= r < self.rows:
                out.append(self.index(c, r))
        return out

    def to_dict(self) -> dict:
        return {"radius": self.radius, "cols": self.cols, "rows": self.rows}
