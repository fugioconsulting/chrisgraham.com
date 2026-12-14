# Lobbying documents index

`data/lobbying/documents.csv` lists every file an Ohio public body sent back to a lobbying public-records request (contracts, unsigned proposals, amendments, renewals, invoices, correspondence, and everything else in the reply), one row per unique file. Same bytes sent twice count once; the note says where else it came.

Columns: doc_id, request_id, public_body, firm, lobbyists, doc_type, signed, date, file_name, pages, first_page_image, pdf_path, monthly_fee_if_stated, note.

- doc_type: signed contract, proposal not signed, amendment, renewal, invoice, correspondence, other, or unclear.
- signed: for agreements and proposals, whether the public body's side is executed (ink, e-signature, DocuSign, /s/). For other types, whether the file bears any signature.
- public_body: the tracker's name for the body when the request has a contract row, otherwise the desk's name for the office asked.
- firm and lobbyists: folded onto the tracker's spelling; lobbyists come from the tracker for that body and firm, otherwise from the names in the document.
- monthly_fee_if_stated: only when the document states a monthly fee or retainer and the quoted words are found word for word in the file's text.
- first_page_image: `docs/lobbying/img/docs/<doc_id>.jpg`, page 1 at 1000px wide.
- pdf_path: `docs/lobbying/records/docs/<doc_id>.pdf`. Not copied for files that are not about lobbying, files over 12 MB, and non-PDF originals (the note says which).

## How it was made (all steps re-runnable; WORK is a scratch folder)
1. `inventory.py`: every incoming file on a lobbying request in the desk's data (zips unpacked, inline signature logos skipped, deduped by SHA-1), with page count and text (pdftotext, OCR when there is no text layer).
2. `items.py`: page 1 text and the likeliest signature page for each file.
3. `render.py`: page-1 JPEGs, plus signature-page images for the visual check.
4. Classification by two cheap models from different vendors (`template.md`, DeepSeek and GLM via cheap.py map --agree), a third (Kimi) breaking ties by majority.
5. Visual check: every file any reader called an agreement or proposal was opened as an image grid (page 1, likeliest signature page, last two pages) and judged from what is on the page (`extra_pages.py`, `sheets.py`). Where the image reading and the text readers disagreed, a second image reader looked again, and remaining disputes were settled by eye in `overrides.csv`.
6. `assemble.py`: writes the CSV, applies `overrides.csv` last.

## Rules added after the adversarial passes (2026-12-14)

- `signed` on agreements means the public body's signature block is signed. A proposal the firm signed but the employer did not is `proposal not signed`, signed `no`. On invoices, purchase orders and forms, `signed` means any approval signature (treasurer, superintendent) shows on the page image; it does not mean a contract was signed.
- `lobbyists` holds names from the tracker for the request and firm, or names read off an agreement or lobbying letter. Names on invoices, orders and registration forms are staff or attendees and are left out.
- PDFs are published only for agreement types (signed contract, proposal not signed, amendment, renewal) up to 12 MB. Everything else has a page-1 image only; the records desk keeps the file.
- No image or PDF is published when page 1 carries tax, bank or check-stub detail (W-9, routing or account numbers, "pay to the order of"), or when any page names the records desk's request address.
- Thin or garbled text layers (about 205 files) were classified from page images instead of text.
- `overrides.csv` holds every field set by eye, with the reason; the reason is appended to the row's note. A `doc_type` set there also decides PDF publication.
