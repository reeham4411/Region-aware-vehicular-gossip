# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A university (NUST PDC) semester project evaluating a leaderless gossip protocol
("Adaptive Region-Aware Geo-Weighted Push-Sum Gossip") for computing per-region average
vehicle speed across a mobile fleet, with no central server. It's both a simulation
codebase (`src/`) and an IEEE-format paper built from that simulation's output
(`paper/`). Team: Asma Imran, Fatima Ali, Adeena Reeham.

Four protocols are compared: Uniform Random Gossip and Fixed GWG (baselines), Fixed GWG
(region-confined) (the key ablation), and Adaptive-GWG (the protocol under study). The
region-confined ablation exists because without it, a comparison would credit adaptive
region management for gains that plain region confinement — a one-line change to the
baseline — already delivers.

**Read the root `README.md` before making claims about results** — it documents what the
project actually found, including a correction of an earlier (v1) version of this work
whose numbers did not survive audit (see "A correction to an earlier version of this
work" in the README). `src/legacy/gwg_simulation_v1.py` is kept only so that audit is
reproducible; do not treat it as a reference implementation or extend it.

## Commands

Setup:
```bash
python3 -m venv venv
source venv/bin/activate
pip install pandas pyarrow numpy matplotlib
```

Full pipeline (from repo root, in order):
```bash
python3 src/extract_speeds.py          # data/raw/*.parquet -> data/processed/nyc_speeds.npy
python3 src/extract_roads.py           # OSM (Overpass API) -> data/processed/road_network.json
python3 src/gwg_simulation.py          # -> results/results.json + results/figures/*.png (a few minutes)
python3 scripts/make_results_sections.py  # results.json -> paper/RESULTS.md, paper/NUMBERS.md
python3 scripts/build_paper.py         # -> paper/FULL_PAPER.md (+ .docx if pandoc installed)
python3 scripts/build_ieee_pdf.py      # optional: -> paper/FULL_PAPER_IEEE.pdf (real two-column IEEE format)
```

`build_ieee_pdf.py` renders `paper/FULL_PAPER.md` through the IEEEtran LaTeX class via
xelatex (Times New Roman, auto-numbered sections/subsections, hanging-indent
references) rather than pandoc's plain single-column `.docx`. It requires a one-time
LaTeX toolchain install (`brew install --cask basictex`, then `tlmgr install ieeetran
fontspec newunicodechar adjustbox amsfonts hyperref` and the packages already listed in
the README) — skip it if that's not installed; `FULL_PAPER.md`/`.docx` remain the
source of truth for content.

`extract_roads.py` needs network access (queries Overpass directly via `urllib`,
no osmnx/geopandas dependency) and only has to run once; its output is cached
and gitignored like `nyc_speeds.npy`. `gwg_simulation.py` requires that cache to
exist — it powers `run_road_mobility_comparison`, the robustness check that
reruns the main comparison with vehicles confined to a real NYC street network
instead of the random-walk mobility model used everywhere else in the paper.

Tests (33 protocol-correctness tests — this is the part that matters, not just a clean run):
```bash
python3 tests/test_gwg.py
# or a single test:
python3 -m pytest tests/test_gwg.py -q -k test_push_sum_conserves_mass
```

Before pushing, run the one-command end-to-end check — it validates raw data, extraction
sanity, the road-network cache, the test suite, a clean simulation run, every field the
paper generator reads, all 11 figures, and paper regeneration, exiting non-zero naming
whatever failed:
```bash
bash scripts/verify_pipeline.sh
```

Audits (reproduce why v1's results were withdrawn):
```bash
python3 scripts/audit_baseline_claims.py   # push-sum, mobility, metrics, statistics
python3 scripts/audit_ablation.py          # the confounded v1 comparison
```

There is no separate linter configured in this repo.

## Architecture

**`src/gwg_simulation.py`** is the entire evaluation harness — protocols, experiments,
statistics, figures, and `results.json` generation all live in one file. Rough order:

- **Config constants** at the top (`GRID_SIZE`, `COMM_RANGE_M`, `MAX_ROUNDS`, `TRIALS`,
  `NODE_COUNTS`, `ADAPTIVE_MIN/MAX_REGION_NODES`, `RESTART_INTERVAL`, etc.) — comments
  next to each explain *why* that value, not just what it is. Read them before changing
  the experiment design; several encode a fix for a specific past defect (e.g.
  `RESTART_INTERVAL` exists because push-sum drifts under mobility if never restarted).
- **`Fleet`** — array-backed vehicle state (numpy arrays, not per-vehicle objects) for
  speed at N=1000 with mobility and 10 trials. Tracks position, heading, speed
  (`congestion_factor()` gives speed real spatial structure — central cells slower, edge
  cells faster — which is what makes "regional average" a meaningful target at all),
  and push-sum `(value, weight)` state.
- **Spatial index** (`build_spatial_buckets`, `neighbourhood_candidates`) — buckets
  vehicles by grid cell, scans a 3x3 cell neighborhood for radio-range peers. This is
  what makes per-round mobility affordable (O(N) rebuild vs. v1's O(N² log N) sort).
- **Region assignment** — `reporting_partition()` is the fixed-grid partition every
  protocol is *scored* against (protocol-independent, so no protocol can lower its own
  error by changing what it's measured against). `adaptive_partition()` is the
  density-driven region logic for Adaptive-GWG: splits dense cells into quadrants,
  merges sparse cells into an existing neighboring region. Region ids are derived from
  geography, never a counter, so mobility can't cause spurious relabeling.
- **`push_sum_send(fleet, i, j)`** — the actual push-sum step (Kempe-Dobra-Gehrke):
  sender keeps half its `(value, weight)`, pushes half to the receiver. Directional, not
  symmetric — this is the property `test_push_sum_is_directional` pins.
- **`select_peer(protocol, ...)`** — peer selection logic for all four protocols in one
  place; the docstring explains what distinguishes each.
- **`run_once()`** — simulates one protocol on one fleet for `MAX_ROUNDS`, returns a
  results dict. **`summarize()`** aggregates trials into means + 95% CIs, correctly
  separating converged from non-converged (censored) runs rather than averaging a
  round-cap into a meaningless number.
- **Experiment sweeps** — `run_main_experiment`, `run_churn_sweep`, `run_mobility_sweep`,
  `run_threshold_sensitivity`, `run_refresh_sweep`, `run_restart_sweep`,
  `run_road_mobility_comparison`, `compute_av_readiness`. Each exists to answer a specific
  methodological question (e.g. the threshold sensitivity sweep exists so the
  adaptive-density claim doesn't rest on one lucky parameter pair;
  `run_road_mobility_comparison` exists so the confinement finding isn't an artefact of
  the random-walk mobility model — it reruns the main comparison with `Fleet`'s
  road-constrained mode, driven by the `RoadNetwork` loaded from
  `data/processed/road_network.json`, a real NYC street graph `src/extract_roads.py`
  fetches via the Overpass API).
- **Figures** (`make_figures`) and **`main()`** — runs everything, prints tables, saves
  figures, writes `results/results.json` (every number the paper cites, machine-readable
  and git-tracked even though `results/figures/` is not).

**Two MAPE metrics are computed everywhere**, and the distinction matters: *micro* MAPE
is averaged over vehicles (dense regions dominate), *macro* MAPE is averaged per-region
then across regions (every region counts equally). v1 called these "global" and
"region," which was misleading since neither is actually global — fixing that naming is
one of the tracked corrections.

**Paper generation is a one-way pipeline, not something to hand-edit:**
```
results/results.json  (tracked in git; everything else here is derived)
        │  scripts/make_results_sections.py
        ▼
paper/RESULTS.md, paper/NUMBERS.md   (GENERATED — edit the generator, not these)
        │  scripts/build_paper.py  (splices with paper/adaptive_gwg_paper.md, sections I-IV/VIII)
        ▼
paper/FULL_PAPER.md (+ .docx via pandoc if installed)
```
`paper/adaptive_gwg_paper.md` holds the hand-written sections and a placeholder that
`build_paper.py` replaces with the generated results sections. If you change what the
paper should say about results, change `make_results_sections.py`'s logic (or the
simulation that produced `results.json`), never `paper/RESULTS.md` or `paper/NUMBERS.md`
directly — they will be silently overwritten and any manual edit will just look like
generator drift to the next person.

`data/`, `results/figures/`, `*.npy`, and `*.parquet` are gitignored by design — they
regenerate in minutes from `data/raw/*.parquet` via the pipeline commands above.
`results/results.json` is the one exception: it's tracked, since it's the evidence the
paper's numbers are checked against.

`context.md` is a session-handoff note for continuing conversations with Claude across
sessions — it is gitignored and not part of the project's deliverables; don't treat its
contents (older result tables, in-progress task lists) as current without checking
`results/results.json` and `git log`.
