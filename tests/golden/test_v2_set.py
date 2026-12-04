"""The v2 evaluation sets (ADR 0017) must stay exactly what generator version 2 makes.

`scenarios/v2/` holds sizes x loads x five severities x five seeds; `scenarios/v2-flat/` holds the
same instances with priority weights off. Seeds are set by load (50: 1 to 5, 75: 6 to 10, 90: 11
to 15), so each eval shard (one seed) holds one load and five instances of every size.
"""

from itertools import product
from pathlib import Path

import pytest

from smartcampus.generator.scenario import dump_scenario, load_scenario
from smartcampus.generator.synth import LOADS, SEVERITIES_V2, SIZES, generate_scenario

ROOT = Path(__file__).parents[2] / "scenarios"
SETS = {"v2": None, "v2-flat": "flat-priority"}
LOAD_SEEDS = {50: range(1, 6), 75: range(6, 11), 90: range(11, 16)}

EXPECTED = sorted(
    f"{size}-l{load}-{severity}-s{seed}.json"
    for size, load, severity in product(SIZES, LOADS, SEVERITIES_V2)
    for seed in LOAD_SEEDS[load]
)


@pytest.mark.parametrize("folder", SETS)
def test_v2_set_holds_exactly_the_agreed_grid(folder: str) -> None:
    assert len(EXPECTED) == 225
    assert sorted(p.name for p in (ROOT / folder).glob("*.json")) == EXPECTED


@pytest.mark.parametrize(("folder", "name"), list(product(SETS, EXPECTED)))
def test_v2_file_is_reproduced_byte_for_byte(folder: str, name: str) -> None:
    path = ROOT / folder / name
    provenance = load_scenario(path).provenance
    assert provenance is not None
    assert provenance.generator_version == "2"
    assert provenance.variant == SETS[folder]
    assert provenance.seed in LOAD_SEEDS[provenance.load]
    assert name == (
        f"{provenance.size}-l{provenance.load}-{provenance.severity}-s{provenance.seed}.json"
    )
    regenerated = generate_scenario(
        provenance.size,
        provenance.load,
        provenance.severity,
        provenance.seed,
        version="2",
        variant=provenance.variant,
    )
    assert path.read_bytes() == dump_scenario(regenerated).encode("utf-8")
