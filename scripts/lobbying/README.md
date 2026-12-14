# Ohio public bodies' lobbying contracts

The public page is chrisgraham.com/lobbying (`docs/lobbying/index.html`, a real page, not a redirect). It shows every lobbying contract an Ohio public body has produced in answer to a public-records request: one card per contract, totals, tables by body type and by firm, and a sortable, filterable spreadsheet with a CSV download.

## Rules
- A value is shown only when the contract's own words state it. Each value carries a verbatim quote and the file and page it came from (`q_<field>` columns). Code checks every quote word for word against the record's text; a value needs two of three readers (code regexes and two cheap models) to agree. Anything else stays blank.
- Body, firm and lobbyists come from the records desk's registry. Start and end fall back to the registry's term only when the contract text can't settle them (`start_source = registry`).
- A row is kept but not counted (`excluded`) when it is the same agreement as another row, or a payment record rather than an agreement.
- Nothing on the page or in these files identifies who made the requests. Request numbers (FOI-0146) are fine.

## Files
- `data/lobbying/contracts.csv`: one row per contract, the only source for the page. Columns include id, request, body, body_type, firm, lobbyists, signed_date, start, end, term_months, renewal, status_today, monthly_fee, monthly_equivalent, annual_value, fee_basis, not_to_exceed, hourly_rate, termination_notice_days, termination_who, termination_for_convenience, expenses, reporting_cadence, deliverables, privilege_claim, conflict_of_interest_clause, assignment_subcontract, indemnification, insurance, governing_law, signer_body, signer_firm, source_file, page_image, record, excluded, and a `q_` quote column for each clause.
- `data/lobbying/photo_sources.csv`: lobbyist headshots, each with the firm web page it came from. Only the firm's own site, only when the picture is labelled with the person's name and holds one face. Blank beats a guess.
- `data/lobbying/lobbyist_contacts.csv`: PRIVATE and gitignored (this repo is public on GitHub, so the file is never committed; the kept copy is ~/fleet-work/private/lobbying/lobbyist_contacts.csv on the MacBook). One row per lobbyist name in contracts.csv with a business email and phone, from Close CRM or the firm's own page (columns name, email, phone, source, close_lead_id, in_close, confidence, notes). For the private artifact only. Never copy it into `docs/`, never read it from `build.py`, and never ship it in the public petethepigeon.com bundle: contact details stay off every public page.
- `data/lobbying/previews/`: desktop and phone screenshots of the page.
- `docs/lobbying/img/pages/<id>.jpg`: the contract's first page (600px wide). `docs/lobbying/img/people/<slug>.jpg`: headshots (300px square).
- `docs/lobbying/records/<id>.pdf`: the record (the contract file, or only its cited pages when the file is large).
- `docs/lobbying/contracts.json` and `docs/lobbying/contracts.csv`: the data feed and the download.
- `scripts/lobbying/build.py`: writes the page, JSON and CSV from `data/lobbying/`. Stdlib only.

## How it updates
The records desk rebuilds the database after each inbox run that adds contract rows (its `bin/lobbying-publish.sh`: OCR, contract finder, extraction, photos, export, `build.py`), commits to the tracker branch and opens or updates a PR. It never pushes to main; the PR ships through the /prod train when labeled `prod-ready`.

## Definitions on the page
- Active: today falls inside the stated term. Open-ended: no end date, or the contract renews itself and no later agreement for the same body and firm was produced. Counted separately from active.
- Per month: the monthly fee, or one twelfth of a yearly amount.
- Cancel on 30 days: the stated notice to cancel is 30 days or less and either party (or the body) may cancel.
- Term buckets: about 1 year = 11 to 13 months, about 2 years = 23 to 25, 3 years or more = 35+.

## Run locally
    python3 scripts/lobbying/build.py
