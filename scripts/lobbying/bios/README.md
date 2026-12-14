# Lobbyist bios (data/lobbying/lobbyist_bios.csv)

How the baseball-card bios were built, 2026-12-14. These scripts are the record of the run; paths in them point at the run's scratch folder.

1. Names: every lobbyist in data/lobbying/contracts.csv (52).
2. Registration (Pete first): match.py finds each name in Pete's JLEC history (lobbying_history.json.gz, monthly JLEC active-agent lists 2009-01 to 2026-11) and LIS member rosters (former_members.json.gz). jlec.py then re-downloads the state's own list for the first month and for Nov 15, 2026 and confirms the agent ID on each. first_year_registered "2009" with years "N+" means the person was already on the first list JLEC publishes, so the true start is earlier.
3. Prior roles: firm pages crawled by code (crawl.py), roles pulled from the saved text by DeepSeek with GLM agreement, plus Gemini web search and three research agents. A role is kept only if gate.py re-opens the page and finds the person's name and the quoted sentence verbatim. Former legislators (overrides.json) are cross-checked against LIS rosters and Pete's people_flow former-member list.
4. Adversarial pass: a separate checker re-downloaded all 215 JLEC monthly lists, re-opened every roles URL and compared each claim. One wording fix (Hanka) and one source note (Hottinger) came out of it; inferred years were removed.

No LinkedIn profiles were opened: LinkedIn blocks scripted reads, and opening profiles in Chris's logged-in Chrome would show him as a viewer to each person.
