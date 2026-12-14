You are classifying one file that an Ohio public body sent in answer to a public-records request for its lobbying contracts. Read the text (it may be OCR, with noise) and answer with ONE JSON object and nothing else.

File: {{file_name}} ({{pages}} pages), from request {{request_id}} to "{{agency_asked}}".
Other files in the same reply: {{other_files_in_reply}}
What the records desk already logged for this request (firm, lobbyists, kind, files): {{registry}}

PAGE 1 TEXT:
<<<
{{page1}}
>>>

LIKELIEST SIGNATURE PAGE (page {{sig_page_no}}):
<<<
{{sig_page}}
>>>

doc_type, pick exactly one, judged by the content, never by the file name:
- "signed contract": an agreement, engagement letter, consulting/services contract, or purchase order carrying contract terms between the public body and a lobbying / government-relations firm or person, that has been executed by the public body (signature, e-signature, "/s/", DocuSign completed, or acceptance signed).
- "proposal not signed": a proposal, quote, draft agreement or engagement letter for lobbying services where the public body's signature block is blank or absent, or it is only a pitch.
- "amendment": changes the terms of an existing lobbying agreement.
- "renewal": extends or renews an existing lobbying agreement for a new term (says renewal, extension, or continues a prior agreement).
- "invoice": a bill, invoice or statement from the firm asking for payment.
- "correspondence": a letter, email, memo, or the firm's update/activity report to the body; also the records office's cover or response letter to the requester.
- "other": anything else (board resolution or minutes, payment ledger, check register, vendor history, W-9, insurance certificate, spreadsheet, blank page, unrelated record).
- "unclear": the text is too garbled or short to tell.

signed: for signed contract / amendment / renewal / proposal not signed: "yes" if the public body's side is executed, "no" if its block is blank or absent, "unclear" if the text cannot show it (handwriting often does not survive OCR: if there is a signature block with a typed name and date filled but no other sign, say "unclear"). For every other type: "yes" if the document visibly bears a signature, "no" if not, "unclear" if you cannot tell.

Return:
{"doc_type": "...", "signed": "yes|no|unclear", "lobbying_related": true or false (is the file about a lobbying / government-relations engagement at all),
 "public_body": "the public employer named in the document (blank if none)", "firm": "the lobbying firm named (blank if none)",
 "lobbyists": ["individual lobbyists or signers for the firm named in the document"],
 "date": "YYYY-MM-DD the document's own date (signature date, letter date, invoice date); blank if none",
 "monthly_fee": number or null (only when the document states a monthly fee or retainer; a yearly fee divided by 12 is NOT allowed here),
 "fee_quote": "verbatim words stating the fee, or blank",
 "signature_evidence": "verbatim words from the text that show signed or unsigned, or blank",
 "note": "one short line: what the document is",
 "verdict": "<doc_type>|<signed>"}
