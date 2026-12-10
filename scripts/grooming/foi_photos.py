#!/usr/bin/env python3
"""Booking photos that arrive in FOI records replies. Same bar as a news photo: the record itself must name the person on
the photo, it must show one face, and a listed case must still have no photo. Faces are located, never matched or identified.

  python3 scripts/grooming/foi_photos.py <reply folder>...          # report only
  python3 scripts/grooming/foi_photos.py --apply <reply folder>...  # save docs/grooming/img/<num>_<last>.jpg, set thumb

A photo is tied to a person only when, in the same record, exactly one listed person's first and last name appears in
(1) the image's file name, else (2) the text of the PDF page the image sits on, else (3) the reply body when the reply
carries exactly one face photo. Anything else is held. Every saved photo gets a line in data/grooming/photo_sources.csv.
Needs macOS (Vision, via eyes.swift), Pillow, and poppler (pdfimages, pdftotext)."""
import csv, os, re, subprocess, sys, tempfile
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
CASES = os.path.join(ROOT, "data/grooming/cases.csv"); IMG = os.path.join(ROOT, "docs/grooming/img")
SOURCES = os.path.join(ROOT, "data/grooming/photo_sources.csv")
TMP = tempfile.mkdtemp(prefix="foiph"); EYES = os.path.join(tempfile.gettempdir(), "grooming_eyes")
EXT = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic")

def eyes(paths):
    if not os.path.exists(EYES): subprocess.run(["swiftc", "-O", HERE + "/eyes.swift", "-o", EYES], check=True, capture_output=True)
    out = {}
    for l in subprocess.run([EYES, *paths], capture_output=True, text=True).stdout.splitlines():
        f = l.split("\t"); out[f[0]] = f
    return out

def words(s): return set(re.findall(r"[a-z]+", s.lower().replace("_", " ")))

def named(text, rows):
    w = words(text)
    return [r for r in rows if {r["name"].split()[0].lower(), re.sub(r"[^a-z]", "", r["name"].split()[-1].lower())} <= w
            or (r["name"].split()[-1].lower() in ("jr.", "jr", "iii", "ii") and {r["name"].split()[0].lower(), r["name"].split()[-2].lower()} <= w)]

def surname(r):
    p = r["name"].lower().split()
    return re.sub(r"[^a-z]", "", p[-2] if p[-1] in ("jr.", "jr", "ii", "iii") and len(p) > 2 else p[-1])

def by_surname(label, body, rows):
    """A file named for a last name only (e.g. GAY.jpg): that surname must belong to exactly one listed person, and the
    same reply (which quotes our request) must name that person in full."""
    w = words(os.path.splitext(label)[0])
    hit = [r for r in rows if surname(r) in w]
    return hit if len(hit) == 1 and named(body, hit) else []

def images(folder):
    """(image path, context text) for every picture in a reply: attachments and pictures inside PDFs."""
    body = open(os.path.join(folder, "body.txt"), errors="ignore").read() if os.path.exists(os.path.join(folder, "body.txt")) else ""
    for f in sorted(os.listdir(folder)):
        p = os.path.join(folder, f)
        if f.lower().endswith(EXT): yield p, f, "", body
        elif f.lower().endswith(".pdf"):
            pre = os.path.join(TMP, re.sub(r"\W", "_", folder[-24:] + f))
            subprocess.run(["pdfimages", "-png", "-p", p, pre], capture_output=True)
            for g in sorted(x for x in os.listdir(TMP) if x.startswith(os.path.basename(pre)) and "-ocr" not in x):
                pg = re.search(r"-(\d+)-\d+\.png$", g).group(1)
                page = subprocess.run(["pdftotext", "-layout", "-f", pg, "-l", pg, p, "-"], capture_output=True, text=True).stdout
                if not re.search(r"[A-Za-z]{3}", page):   # a scanned page has no text layer: read the names printed on it
                    try:   # render the page: the printed names can sit in a separate layer from the photo
                        subprocess.run(["pdftoppm", "-r", "150", "-png", "-f", pg, "-l", pg, "-singlefile", p, pre + "-ocr" + pg], capture_output=True)
                        page = subprocess.run(["tesseract", pre + "-ocr" + pg + ".png", "-"], capture_output=True, text=True).stdout
                    except OSError: page = ""
                yield os.path.join(TMP, g), f"{f} page {int(pg)}", page, body

def photo_block(im):
    """A scanned sheet (photo printed on a white page): return just the photo. Anything else comes back whole."""
    g = im.convert("L").resize((im.width // 4 or 1, im.height // 4 or 1)); w, h = g.size; px = g.load()
    def runs(n, frac, need):
        best, start = (0, 0), None
        for i in range(n + 1):
            on = i < n and frac(i) >= need
            if on and start is None: start = i
            if not on and start is not None:
                if i - start > best[1] - best[0]: best = (start, i)
                start = None
        return best
    y0, y1 = runs(h, lambda y: sum(px[x, y] < 225 for x in range(w)) / w, 0.25)
    if y1 - y0 < 30: return im
    x0, x1 = runs(w, lambda x: sum(px[x, y] < 225 for y in range(y0, y1)) / (y1 - y0), 0.6)
    if x1 - x0 < 30 or (x1 - x0) * (y1 - y0) > 0.6 * w * h: return im
    return im.crop((x0 * 4, y0 * 4, x1 * 4, y1 * 4))

def main():
    apply = "--apply" in sys.argv; folders = [a for a in sys.argv[1:] if a != "--apply"]
    rows = list(csv.DictReader(open(CASES, encoding="utf-8"))); cols = list(rows[0].keys())
    report, saved = [], []
    for folder in folders:
        req = (re.search(r"FOI-\d+", os.path.abspath(folder)) or re.search(r"", "")).group() or os.path.basename(folder)
        cand = []
        for p, label, page, body in images(folder):
            try:
                im = Image.open(p); w, h = im.size
            except Exception: continue
            if min(w, h) < 120 or os.path.getsize(p) < 6000: continue          # signature logos and icons
            cand.append((p, label, page, body))
        faces = eyes([c[0] for c in cand]) if cand else {}
        one = [c for c in cand if faces.get(c[0], ["", "", "", "NOFACE"])[3] != "NOFACE" and faces[c[0]][7] == "1"]
        for p, label, page, body in cand:
            f = faces.get(p, ["", "", "", "NOFACE", "0"])
            if f[3] == "NOFACE": continue
            if f[7] != "1": report.append(f"HOLD {req} {label}: {f[7]} faces"); continue
            who = named(label, rows) or named(page, rows) or by_surname(label, body, rows) or (named(body, rows) if len(one) == 1 else [])
            why = ("file name" if named(label, rows) else "PDF page text" if named(page, rows)
                   else "file name surname + full name in the reply" if by_surname(label, body, rows) else "reply body, only photo in the reply")
            if len(who) != 1: report.append(f"HOLD {req} {label}: record names {len(who)} listed people with this photo"); continue
            r = who[0]
            if r["thumb"]: report.append(f"SKIP {req} {label}: {r['name']} already has a photo"); continue
            if r["name"] in saved: continue
            im = Image.open(p).convert("RGB")
            # keep the whole record photo (the tracker aligns eyes from it); only shrink the longest side to 700px
            key = f"{int(r['num']):02d}_{re.sub(r'[^a-z]', '', r['name'].split()[-1].lower() if r['name'].split()[-1].lower() not in ('jr.','jr','ii','iii') else r['name'].split()[-2].lower())}.jpg"
            report.append(f"PHOTO {req} {label} -> {r['name']} ({why}){'' if apply else ' [report only]'}")
            if apply:
                im = photo_block(im); im.thumbnail((700, 700), Image.LANCZOS); im.save(os.path.join(IMG, key), quality=88)
                r["thumb"] = key; saved.append(r["name"])
                new = not os.path.exists(SOURCES)
                with open(SOURCES, "a", newline="") as o:
                    wr = csv.writer(o)
                    if new: wr.writerow(["name", "thumb", "origin", "file", "tied_by"])
                    wr.writerow([r["name"], key, f"{req} records reply", label, why])
    if saved:
        with open(CASES, "w", newline="", encoding="utf-8") as o:
            wr = csv.DictWriter(o, fieldnames=cols); wr.writeheader(); wr.writerows(rows)
    print("\n".join(report) or "no booking photos in these replies")

if __name__ == "__main__": main()
