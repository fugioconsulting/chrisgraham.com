# JLEC public employers: how much have we covered?

Built 2026-12-14 from the raw Ohio JLEC lobbyist registry (OLAC active-agent rosters), the FOI desk ledger and `contracts.csv`.

## The number

Of the **350 Ohio public bodies** registered with JLEC as employers of lobbyists (any roster date in 2025 or 2026):

- **236 (67.4%) have a public records request from us.**
- **43 (12.3%) have sent us a contract** (at least one lobbying agreement in `contracts.csv`).
- Proposals only: **0**. No body has sent a proposal without a signed agreement; the one "proposal" file on record (Auburn Career Center) is a fully executed agreement and counts as a contract.

Local bodies only (leaving out the 74 state agencies, whose registrants are mostly in-house legislative liaisons): **276** bodies, **207 (75.0%) requested**, **43 (15.6%) with a contract**.

Of the 236 we asked: 43 sent contracts, 99 replied without one, 94 have not replied.

## By body type

| body_type | public bodies | requested | % requested | contract on file | % with contract |
|---|---|---|---|---|---|
| school | 46 | 32 | 69.6% | 7 | 15.2% |
| county | 32 | 28 | 87.5% | 6 | 18.8% |
| city | 87 | 65 | 74.7% | 14 | 16.1% |
| township | 19 | 13 | 68.4% | 2 | 10.5% |
| university | 26 | 22 | 84.6% | 5 | 19.2% |
| hospital | 2 | 0 | 0.0% | 0 | 0.0% |
| authority | 55 | 42 | 76.4% | 7 | 12.7% |
| state agency | 74 | 29 | 39.2% | 0 | 0.0% |
| other | 9 | 5 | 55.6% | 2 | 22.2% |
| **all** | **350** | **236** | **67.4%** | **43** | **12.3%** |

## Files

- `jlec_public_employers.csv`: the 350 public bodies, then 30 unsure ones (listed, not counted).
- `jlec_employers_classified.csv`: all 2,893 JLEC employers with the public/not-public call and its reason, so the denominator can be rechecked.
- `lobbyists_no_contracts.csv`: 512 of the 549 people registered for these public bodies who are not named in `contracts.csv`.

## Method

1. **Registry.** Downloaded the official OLAC CSV `ActivityByDate/ActiveAgentDetails` for five dates (2025-01-15, 2025-06-30, 2025-12-31, 2026-06-30, 2026-12-14). Union of employer names: 2,893. `registration_years` = years in which the employer appears on a roster. `source_url` is the roster export for the latest date it appears.
2. **Public or not.** Conservative definition: school districts, ESCs, career centers, community schools (public schools under ORC 3314), counties and county offices and boards, cities, villages, townships, public universities and community colleges, publicly owned hospitals, port, transit, water, sewer, park, solid waste and transportation improvement districts, libraries, councils of governments, state agencies, boards, commissions and retirement systems. Associations OF public bodies (Ohio Municipal League, County Commissioners Association, Inter-University Council and the like) are **not** public bodies. Each name got independent calls from a free model (DeepSeek, GLM or Gemini) and from Claude Haiku, plus a name-pattern rule; where they disagreed (131 names) the call was made by hand and is marked `[reviewed by hand]`. Every call carries its reason.
3. **In our FOI set.** Matched to the 951 requests in the FOI desk ledger by name: token sets after dropping filler words (the, of, Ohio, board, commissioners) and a few safe suffixes (district, community, office). 35 close calls were settled by hand and say so in `match_note` (13 same body, 21 a different body such as a city whose school district we asked instead, 1 left fuzzy). JLEC's own employer address settled the township names that exist in several counties. Fuzzy matches are **not** counted as requested.
4. **Status.** `contracts received` = a non-excluded row in `contracts.csv` for that request. `replied no contracts` = ledger status responded, fulfilled, denied or closed with no contract row (payment records alone, as for Butler Tech, do not count). `requested no reply` = ledger status sent.
5. **Recount.** A separate script, sharing no code with the build, re-read the raw roster CSVs (2,893 employers, all present), recounted the public rows, re-matched to the ledger with a stricter matcher and rechecked contracts. Same totals: 350 / 236 / 43. The strict matcher missed 53 matches the build found (name variants such as "Belmont County Commissioners" vs "Belmont County Board of Commissioners"); a sample of 19 was checked by hand and every one was the same body. Every request with a contract in `contracts.csv` ties to a public JLEC employer.

## What is NOT known

- **Short registrations between the five roster dates are missed.** A body that registered and ended inside one gap does not appear.
- **Public-body calls rest on the name** plus model knowledge, not on charters. The 30 unsure names (development corporations, land banks, American Municipal Power, JobsOhio, fire departments that may be volunteer nonprofits, and similar) are left out of both numerator and denominator.
- **Firms.** JLEC rosters do not name the lobbyist's firm. `firms` and `firm` come only from `contracts.csv` and `photo_sources.csv`; blank means unknown, not in-house.
- **In-house staff are included** in `lobbyists_no_contracts.csv`. Most state agency and university registrants are employees, who would never have a contract.
- **"Replied no contracts" is not "has no contract."** Some replies were acknowledgements or partial; the ledger status does not say which.
- **Ballville Township** is left fuzzy: our request went to its park ranger department.
- **The FOI ledger is the live desk's copy as of today** (951 requests); requests sent after this build are not counted.
