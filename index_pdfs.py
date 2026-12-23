"""arxiv.html-dəki rəsmi DİM PDF-lərinin mətnini bazaya yazır.
pip install pypdf psycopg2-binary
DATABASE_URL mühit dəyişəni varsa Postgres, yoxdursa examora.db (SQLite)."""
import io, os, re, sqlite3, urllib.request
from pathlib import Path
from pypdf import PdfReader

base = Path(__file__).resolve().parent
docs, year, exam = [], None, None
for line in (base / "arxiv.html").read_text(encoding="utf-8").splitlines():
    key = re.match(r"\s{6}(\w+): \[", line)
    if key:
        k = key.group(1).lower()
        year = None
        exam = ("Qəbul imtahanı" if "blok" in k else "11-ci sinif buraxılış" if "11" in k
                else "9-cu sinif buraxılış" if "9" in k else None)
    y = re.search(r"\byear: (\d{4})", line)
    if y:
        year = int(y.group(1))
    m = re.search(r'title: "([^"]+)".*url: "(https://dim\.gov\.az/[^"]+\.pdf)"', line)
    if m and exam and year:
        docs.append((exam, year, m.group(1), m.group(2)))
print(len(docs), "rəsmi PDF tapıldı")

url_db = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
if url_db:
    import psycopg2
    con, mark = psycopg2.connect(url_db), "%s"
else:
    con, mark = sqlite3.connect(base / "examora.db"), "?"
cur = con.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS exam_pages(url TEXT, page INTEGER, exam TEXT, "
            "year INTEGER, title TEXT, body TEXT, PRIMARY KEY(url, page))")
for exam, year, title, url in docs:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=60).read()
        pages = [(p.extract_text() or "").strip() for p in PdfReader(io.BytesIO(data)).pages]
    except Exception as e:
        print("XƏTA", year, title, e)
        continue
    cur.execute(f"DELETE FROM exam_pages WHERE url={mark}", (url,))
    for n, body in enumerate(pages, 1):
        if len(body) > 50:
            cur.execute(f"INSERT INTO exam_pages VALUES({','.join([mark] * 6)})",
                        (url, n, exam, year, title, body.replace("\x00", "")))
    con.commit()
    print("OK" if any(len(b) > 50 for b in pages) else "MƏTN YOXDUR (skan)", year, title)
