"""Build and check the Pete lobbyist-headshot upload tarball from the tracker's photos.

Pete (statehouseai.com) shows a lobbyist photo only when a file is named by its slug rule
(server.py _lobbyist_photo_url): lowercase, drop , . ' and ", strip, whitespace runs to one hyphen.
The tracker names files by its own rule (build.py slug). This maps one to the other.

  python3 scripts/lobbying/pete_upload.py build OUT.tar.gz   # write the tarball
  python3 scripts/lobbying/pete_upload.py check OUT.tar.gz   # extract, hash, re-derive every slug

Members: every contract lobbyist with a found tracker photo, named by Pete's slug, except the slugs
Pete already serves (data/lobbying/pete-upload/pete_served.txt), which are never overwritten.
Nothing here uploads anything.
"""
import csv, hashlib, io, os, re, sys, tarfile, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data", "lobbying")
PEOPLE = os.path.join(ROOT, "docs", "lobbying", "img", "people")
SERVED = os.path.join(DATA, "pete-upload", "pete_served.txt")


def pete_slug(name):
    return re.sub(r"\s+", "-", re.sub(r"[,.'\"]", "", name.lower()).strip())


def tracker_slug(name):  # same as scripts/lobbying/build.py slug()
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"\b[a-z]\.\s*|,?\s*(iii|jr\.?|ii)\b", "", name.lower())).strip("-")


def names():
    out = set()
    for r in csv.DictReader(open(os.path.join(DATA, "contracts.csv"), encoding="utf-8")):
        out.update(x.strip() for x in (r.get("lobbyists") or "").split(";") if x.strip())
    return sorted(out)


def served():
    return {l.split("#")[0].strip() for l in open(SERVED, encoding="utf-8") if l.split("#")[0].strip()}


def plan():
    photos = {r["slug"]: r for r in csv.DictReader(open(os.path.join(DATA, "photo_sources.csv"), encoding="utf-8"))}
    skip = served()
    members = {}
    for n in names():
        p = photos.get(tracker_slug(n))
        if not p or p["status"] != "found" or not p["photo"]:
            continue
        ps = pete_slug(n)
        if ps in skip:
            continue
        src = os.path.join(PEOPLE, p["photo"])
        ext = os.path.splitext(p["photo"])[1].lower().replace(".jpeg", ".jpg")
        assert ext in (".jpg", ".png"), p["photo"]
        assert os.path.exists(src), src
        members[ps + ext] = (n, src)
    return members


def build(out):
    members = plan()
    with tarfile.open(out, "w:gz", format=tarfile.USTAR_FORMAT) as t:
        for arc in sorted(members):
            data = open(members[arc][1], "rb").read()
            ti = tarfile.TarInfo(arc)
            ti.size, ti.mtime, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = len(data), 1797206400, 0o644, 0, 0, "", ""
            t.addfile(ti, io.BytesIO(data))
    print(f"{out}: {len(members)} files")


def check(path):
    members = plan()
    pete_names = {pete_slug(n) for n in names()}
    skip = served()
    errors = []
    with tarfile.open(path, "r:gz") as t, tempfile.TemporaryDirectory() as d:
        got = t.getmembers()
        for m in got:
            base, ext = os.path.splitext(m.name)
            if not m.isfile() or "/" in m.name or m.name.startswith("._") or m.name.startswith("."):
                errors.append(f"bad member {m.name}")
            if ext not in (".jpg", ".png"):
                errors.append(f"bad extension {m.name}")
            if base not in pete_names:
                errors.append(f"{m.name}: no contracts.csv name gives this slug")
            if base in skip:
                errors.append(f"{m.name}: Pete already serves this slug")
        t.extractall(d, filter="data")
        for arc, (n, src) in members.items():
            p = os.path.join(d, arc)
            if not os.path.exists(p):
                errors.append(f"missing {arc} ({n})")
            elif hashlib.sha256(open(p, "rb").read()).digest() != hashlib.sha256(open(src, "rb").read()).digest():
                errors.append(f"hash differs {arc}")
        extra = {m.name for m in got} - set(members)
        errors += [f"unexpected {x}" for x in sorted(extra)]
    for e in errors:
        print("FAIL", e)
    print(f"{path}: {len(got)} members, {len(errors)} problems")
    return not errors


if __name__ == "__main__":
    cmd, path = sys.argv[1], sys.argv[2]
    if cmd == "build":
        build(path)
    else:
        sys.exit(0 if check(path) else 1)
