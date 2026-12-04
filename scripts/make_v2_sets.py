"""Write scenarios/v2/ and scenarios/v2-flat/ (ADR 0017); tests/golden/test_v2_set.py checks."""

from itertools import product
from pathlib import Path

from smartcampus.generator.scenario import save_scenario
from smartcampus.generator.synth import LOADS, SEVERITIES_V2, SIZES, generate_scenario

ROOT = Path(__file__).parents[1] / "scenarios"
SETS = {"v2": None, "v2-flat": "flat-priority"}
LOAD_SEEDS = {50: range(1, 6), 75: range(6, 11), 90: range(11, 16)}

if __name__ == "__main__":
    for folder, variant in SETS.items():
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
        for size, load, severity in product(SIZES, LOADS, SEVERITIES_V2):
            for seed in LOAD_SEEDS[load]:
                problem = generate_scenario(
                    size, load, severity, seed, version="2", variant=variant
                )
                save_scenario(problem, ROOT / folder / f"{size}-l{load}-{severity}-s{seed}.json")
