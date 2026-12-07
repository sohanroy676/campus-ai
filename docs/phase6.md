# Phase 6 walkthrough: uncertainty and maintenance

Phase 6 (ADR 0020) adds three tools for facilities and the officer. All numbers in the models are
assumptions: there is no repair-time, asset or meter data yet. They steer choices; they do not
claim savings.

## How sure is the repair estimate?

```
smartcampus risk scenarios/v2/small-l75-room-s6.json --quantile 0.8 --samples 200
```

prints, for the plan made on the estimate and for a plan made on the 80th percentile of each repair
length: cancellations, people moved, and how many classes a longer repair would hit again (mean,
chance of any, worst). On that instance: estimate 595 people moved and a 50% chance of a second
re-plan; P80 739 people moved and none. The officer chooses. Repair lengths are lognormal around
the estimate (`--spread`, default 0.5).

## Which rooms are likely to fail?

```
smartcampus room-risk scenarios/dev/ac-failure.json docs/examples/maintenance/assets.csv --out with-risk.json
```

reads an asset register (`id, room, kind, age_years, life_years, faults_90d, days_since_service`)
and writes each room's chance of a failure in the next 7 days into the scenario. With
`[objective] risk_per_person = 1` (on in the `india` preset), a class that has to move avoids risky
rooms when a safer one fits.

## When can maintenance happen?

```
smartcampus maintain scenarios/dev/ac-failure.json docs/examples/maintenance/jobs.csv --crews 1 --out with-jobs.json
```

puts each job (`id, room, minutes, due_day`) into the earliest idle slot of its room, riskiest
rooms first, and writes the jobs as planned `maintenance` closures, so later re-plans keep out of
them. A job with no idle slot before its due day is listed (exit code 1).
