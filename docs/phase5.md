# Phase 5 walkthrough: energy

Phase 5 (ADR 0021) estimates the energy a week's timetable needs for cooling and proposes room
changes (times fixed) that let wasteful zones stay off. Everything is an estimate from configured
loads: the system reads the timetable and gives advice; it never controls a building and claims
no savings without meter data.

## Configure

```toml
[energy]
target = "cost"        # or "carbon", "peak"
max_moves = 20         # the reassignment moves at most this many classes a week

[[energy.zones]]
id = "block-a"
rooms = ["Lec-A1"]
kw = 10.0              # load while conditioned
lead_min = 30          # pre-cooling before the first class of a run

[[energy.tariff]]      # price per kWh by hour of day; bands cover all 24 hours
from_hour = 0
to_hour = 24
value = 7.5

[[energy.carbon]]      # grams of CO2 per kWh
from_hour = 0
to_hour = 24
value = 710
```

A full example for the demo campus is `docs/examples/energy/campus.toml`.

## Use

```
smartcampus energy scenarios/dev/ac-failure.json --config docs/examples/energy/campus.toml --reassign
```

prints kWh, cost, CO2 and peak; for each zone the hours conditioned, occupied and wasted (lead
time and short gaps); and, with `--reassign`, the classes to move and the estimate after. Every
proposed timetable passes all hard rules. `--target` overrides the configured target.
