"""Checks for the lobbyist photos and the Pete upload tarball. Run: python3 scripts/lobbying/test_pete_upload.py"""
import csv, io, os, sys, tarfile, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pete_upload as pu  # noqa: E402

TARBALL = os.path.join(pu.DATA, "pete-upload", "lobbyist-headshots-upload-2026-12-14b.tar.gz")


def test_pete_slug_rule():
    assert pu.pete_slug("Terrence O'Donnell") == "terrence-odonnell"
    assert pu.pete_slug("Charles H. Gerhardt, III") == "charles-h-gerhardt-iii"
    assert pu.pete_slug("Lee C. Weingart") == "lee-c-weingart"
    assert pu.pete_slug("Jamie Beier Grant") == "jamie-beier-grant"


def test_every_found_photo_is_a_300_square_jpg():
    from PIL import Image
    rows = list(csv.DictReader(open(os.path.join(pu.DATA, "photo_sources.csv"), encoding="utf-8")))
    for r in rows:
        if r["status"] != "found":
            assert r["evidence"].startswith("Not found"), r["slug"]
            continue
        p = os.path.join(pu.PEOPLE, r["photo"])
        im = Image.open(p)
        assert im.format == "JPEG" and im.size == (300, 300), (r["slug"], im.format, im.size)
        assert r["source_url"].startswith("http") and r["evidence"], r["slug"]


def test_every_contract_name_has_a_photo_row():
    rows = {r["slug"]: r for r in csv.DictReader(open(os.path.join(pu.DATA, "photo_sources.csv"), encoding="utf-8"))}
    missing = [n for n in pu.names() if pu.tracker_slug(n) not in rows]
    assert not missing, missing


def test_tarball_checks_clean():
    assert pu.check(TARBALL)


def test_check_catches_a_served_slug_and_a_directory():
    with tempfile.TemporaryDirectory() as d:
        bad = os.path.join(d, "bad.tar.gz")
        with tarfile.open(TARBALL) as src, tarfile.open(bad, "w:gz") as t:
            for m in src.getmembers():
                t.addfile(m, src.extractfile(m))
            for name in ("josh-rubin.jpg", "sub/x.jpg"):
                ti = tarfile.TarInfo(name); ti.size = 3
                t.addfile(ti, io.BytesIO(b"abc"))
        assert not pu.check(bad)


if __name__ == "__main__":
    fails = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f(); print("ok", k)
            except AssertionError as e:
                fails += 1; print("FAIL", k, e)
    sys.exit(1 if fails else 0)
