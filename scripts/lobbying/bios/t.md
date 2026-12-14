You are researching ONE Ohio statehouse lobbyist for a fact card. Use web search and open pages.
Person: {{name}} (state lobbying registry name: {{jlec_name}}). Current lobbying firm(s): {{firms}}. Based in Ohio.
Find: (1) their firm bio page or another page that describes their career BEFORE lobbying (prior government jobs, elected offices, agency or legislative staff roles, association jobs). (2) Their LinkedIn profile URL if a search result shows it.
Rules: Only accept a page that names this person AND this firm or Ohio lobbying, so it is the same person. Never guess. Copy an exact sentence from the page as evidence, verbatim, character for character.
Return JSON only:
{"previous_roles":"short plain text, at most 2 roles with years if stated, e.g. Former state senator (R), 2011-2018; or empty","source_url":"the page you opened that states it","evidence_quote":"verbatim sentence from that page containing the role","linkedin_url":"https://www.linkedin.com/in/... or empty","former_ohio_legislator":"yes/no/unknown","notes":"what you searched if nothing found"}
