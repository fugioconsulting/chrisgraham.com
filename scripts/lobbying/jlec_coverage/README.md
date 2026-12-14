# JLEC public-employer coverage build (2026-12-14)

Produces `data/lobbying/jlec_public_employers.csv`, `jlec_employers_classified.csv`, `lobbyists_no_contracts.csv` and the numbers in `jlec_coverage_summary.md`.

1. Download rosters: `https://www2.jlec-olig.state.oh.us/OLAC/Reports/ActivityByDate/ActiveAgentDetails?Date=YYYY-MM-DD` for 2025-01-15, 2025-06-30, 2025-12-31, 2026-06-30, 2026-12-14.
2. `classify.py` unions employers and adds a name-pattern guess.
3. Model calls (prompt in `t.md`, free lane via the delegate skill's `cheap.py`, plus Claude Haiku) give each name a public/not call.
4. `overrides.csv` (public-body calls made by hand) and `foihand.json` (FOI name matches settled by hand) are the human decisions.
5. `build.py` joins rosters, calls, the FOI desk ledger and `contracts.csv`; `write.py` writes the files; `recount.py` is the independent recount.

Paths in the scripts point at the scratch folder and the FOI desk on the MacBook; edit them to rerun.
