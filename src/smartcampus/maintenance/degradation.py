"""A simple degradation model: room failure risk from an asset register (Phase 6, ADR 0020).

Each asset (an AC unit, a power board, a projector ...) has a daily failure hazard that grows with
age relative to its expected life, with recent faults and with time since its last service:

    hazard = base[kind] x (age / life) ** 2 x (1 + 0.5 x faults in 90 days) x (1 + days since
             service / 365), capped at 0.5 a day

A room's risk is the chance that at least one of its assets fails in the next `horizon_days`, in
whole percent. The constants are assumptions, not fitted to data: no campus meter or maintenance
data exists yet. The risk only steers placement (stage P) and maintenance order; it never
claims a saving.
"""

import csv
import io
from dataclasses import dataclass
from pathlib import Path

from smartcampus.domain.entities import Campus

# Daily hazard of a new asset at the end of its expected life (assumed, not measured).
BASE_DAILY_HAZARD: dict[str, float] = {"ac": 0.004, "power": 0.002, "projector": 0.003}
DEFAULT_BASE = 0.003
MAX_DAILY_HAZARD = 0.5
MAX_REGISTER_BYTES = 2_000_000


@dataclass(frozen=True)
class Asset:
    id: str
    room_id: str
    kind: str
    age_years: float
    life_years: float
    faults_90d: int = 0
    days_since_service: int = 0

    def daily_hazard(self) -> float:
        base = BASE_DAILY_HAZARD.get(self.kind, DEFAULT_BASE)
        wear = (self.age_years / self.life_years) ** 2
        history = 1 + 0.5 * self.faults_90d
        service = 1 + self.days_since_service / 365
        return min(base * wear * history * service, MAX_DAILY_HAZARD)


class AssetError(Exception):
    """The asset register cannot be read; the message names the line."""


def read_assets(path: Path) -> list[Asset]:
    """`assets.csv`: id, room, kind, age_years, life_years, [faults_90d], [days_since_service]."""
    try:
        if path.stat().st_size > MAX_REGISTER_BYTES:
            raise AssetError(f"{path.name}: over the {MAX_REGISTER_BYTES}-byte limit")
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise AssetError(f"{path.name}: cannot read as UTF-8 text ({error})") from error
    assets = []
    for number, row in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        try:
            asset = Asset(
                id=row["id"].strip(),
                room_id=row["room"].strip(),
                kind=row["kind"].strip().lower(),
                age_years=float(row["age_years"]),
                life_years=float(row["life_years"]),
                faults_90d=int(row.get("faults_90d") or 0),
                days_since_service=int(row.get("days_since_service") or 0),
            )
        except (KeyError, ValueError, AttributeError) as error:
            raise AssetError(f"{path.name}:{number}: bad row ({error})") from error
        if asset.age_years < 0 or asset.life_years <= 0 or asset.faults_90d < 0:
            raise AssetError(f"{path.name}:{number}: ages must be >= 0 and life > 0")
        if asset.days_since_service < 0:
            raise AssetError(f"{path.name}:{number}: days_since_service must be >= 0")
        assets.append(asset)
    return assets


def room_risk(assets: list[Asset], horizon_days: int = 7) -> dict[str, int]:
    """Per room, the chance in percent that some asset fails within the horizon."""
    survive: dict[str, float] = {}
    for asset in assets:
        survive[asset.room_id] = survive.get(asset.room_id, 1.0) * (
            (1 - asset.daily_hazard()) ** horizon_days
        )
    return {room: min(100, round(100 * (1 - p))) for room, p in sorted(survive.items())}


def with_risk(campus: Campus, risk: dict[str, int]) -> Campus:
    """The campus with each room's risk set (rooms not in `risk` keep theirs)."""
    unknown = sorted(set(risk) - {r.id for r in campus.rooms})
    if unknown:
        raise AssetError(f"assets in unknown room(s): {', '.join(unknown)}")
    rooms = tuple(
        r.model_copy(update={"risk": risk[r.id]}) if r.id in risk else r for r in campus.rooms
    )
    return Campus.model_validate({**dict(campus), "rooms": rooms})
