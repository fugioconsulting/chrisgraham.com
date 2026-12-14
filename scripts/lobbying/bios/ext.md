Below is text copied from web pages (lowercased). Person: {{name}}, an Ohio lobbyist at {{firms}}.
Using ONLY this text, say what roles this person held BEFORE their current firm job (government jobs, elected office, legislative or agency staff, association or company jobs). Ignore other people on the page. If the text is about a different person or names no prior role for this person, return empty strings.
Return JSON only: {"previous_roles":"short plain text, max 2 roles, years only if the text gives them, sentence case","source_url":"the [PAGE url] the quote is from","evidence_quote":"an exact substring copied character for character from that page text, 8 to 40 words, containing the role","former_ohio_legislator":"yes only if the text says they served in the Ohio House or Ohio Senate as a member, else no"}

{{pages}}
