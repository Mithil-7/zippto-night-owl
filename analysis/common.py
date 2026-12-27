import pathlib, re, urllib.request, zipfile, duckdb
ROOT = pathlib.Path(__file__).resolve().parents[1]
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"

def raw_dir():
    d = ROOT / "data_raw"
    hit = list(d.rglob("orders.csv"))
    if not hit:
        d.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL, d / "data.zip")
        zipfile.ZipFile(d / "data.zip").extractall(d)
        hit = list(d.rglob("orders.csv"))
    return hit[0].parent

def connect():
    con = duckdb.connect()
    con.execute((ROOT / "sql/01_clean.sql").read_text().replace("{raw}", raw_dir().as_posix()))
    return con

def answer_queries():
    parts = re.split(r"^-- @(Q\d+) (.*)$", (ROOT / "sql/02_answers.sql").read_text(), flags=re.M)
    return [(parts[i], parts[i+1], parts[i+2].strip()) for i in range(1, len(parts), 3)]
