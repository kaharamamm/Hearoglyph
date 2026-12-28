"""What the assistant knows: files and notes in data/assistant/knowledge, read as text, and the questions it had no answer for."""
import csv, datetime, io, os, re, shutil, subprocess, tempfile, zipfile
import xml.etree.ElementTree as X

from . import FILES
from .words import t as say
DIR, OPEN = os.path.join(FILES, "knowledge"), os.path.join(FILES, "unanswered.txt")
FAQ = "faq.txt"
KINDS = (".pdf", ".docx", ".xlsx", ".csv", ".txt", ".md")
LIMIT = 200_000          # characters of all of it together; it is sent with every conversation
PDF = next((p for p in (shutil.which("pdftotext"), r"C:\Program Files\Git\mingw64\bin\pdftotext.exe") if p and os.path.exists(p)), None)


class Problem(Exception): pass


def tag(e): return e.tag.rsplit("}", 1)[-1]
def find(e, name): return [x for x in e.iter() if tag(x) == name]

def _pdf(path):
    if not PDF: raise Problem(say("no_pdf"))
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(path, d + "/a.pdf")          # a plain name: the reader does not take every letter
        r = subprocess.run([PDF, "-layout", "-enc", "UTF-8", "a.pdf", "a.txt"], cwd=d, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if not os.path.exists(d + "/a.txt"): raise Problem(say("pdf_locked" if b"assword" in r.stderr else "pdf_bad"))
        t = open(d + "/a.txt", encoding="utf8", errors="replace").read()
    return re.sub(r" {3,}", "   ", t), say("pages", max(1, t.count("\f")))

def _docx(path):
    body = find(X.fromstring(zipfile.ZipFile(path).read("word/document.xml")), "body")[0]
    def words(e): return "".join(x.text or "" if tag(x) == "t" else "\t" if tag(x) == "tab" else "\n" if tag(x) == "br" else "" for x in e.iter())
    out = []
    def walk(e):
        for x in e:
            if tag(x) == "p": out.append(words(x))
            elif tag(x) == "tbl": out.extend(" | ".join(" ".join(words(p) for p in find(c, "p")) for c in r if tag(c) == "tc") for r in x if tag(r) == "tr")
            elif tag(x) in ("sdt", "sdtContent"): walk(x)
    walk(body); t = "\n".join(out)
    return t, say("words", len(t.split()))

def _xlsx(path):
    z = zipfile.ZipFile(path); names = set(z.namelist()); get = lambda n: X.fromstring(z.read(n))
    shared = ["".join(t.text or "" for t in find(s, "t")) for s in find(get("xl/sharedStrings.xml"), "si")] if "xl/sharedStrings.xml" in names else []
    dates = set()
    if "xl/styles.xml" in names:
        st = get("xl/styles.xml"); own = {f.get("numFmtId"): re.sub(r'"[^"]*"|\[[^\]]*\]', "", f.get("formatCode", "")).lower() for f in find(st, "numFmt")}
        for x in find(st, "cellXfs"):
            for i, f in enumerate(x):
                n = f.get("numFmtId", "0")
                if n.isdigit() and 14 <= int(n) <= 22 or re.search(r"[dy]|h+:", own.get(n, "")): dates.add(str(i))
    links = {r.get("Id"): r.get("Target") for r in get("xl/_rels/workbook.xml.rels")}
    out, count = [], 0
    for s in find(get("xl/workbook.xml"), "sheet"):
        if s.get("state", "visible") != "visible": continue
        target = links[next(v for k, v in s.attrib.items() if k.endswith("}id"))]; rows = []
        for r in find(get(target.lstrip("/") if target.startswith("/") else "xl/" + target), "row"):
            line = {}
            for c in r:
                col = 0
                for ch in re.match("[A-Z]*", c.get("r", "")).group(): col = col * 26 + ord(ch) - 64
                col = col or len(line) + 1; v = next((x.text for x in c if tag(x) == "v"), None); kind = c.get("t")
                if kind == "inlineStr": v = "".join(t.text or "" for t in find(c, "t"))
                elif v is None: continue
                elif kind == "s": v = shared[int(v)]
                elif kind == "b": v = say("yes" if v == "1" else "no")
                elif kind in (None, "n"):
                    if c.get("s") in dates:
                        d = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v)); v = d.strftime("%H:%M" if float(v) < 1 else "%d.%m.%Y" if float(v) % 1 == 0 else "%d.%m.%Y %H:%M")
                    else: v = "%.10g" % float(v)
                if v: line[col] = " ".join(v.split())
            if line: rows.append(" | ".join(line.get(i, "") for i in range(1, max(line) + 1)))
        if rows: out.append(say("sheet", s.get("name")) + "\n" + "\n".join(rows)); count += len(rows)
    return "\n\n".join(out), say("rows", count)

def _text(path):
    b = open(path, "rb").read()
    for c in ("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "cp1254", "latin-1"):
        try: t = b.decode(c); break
        except UnicodeDecodeError: pass
    t = t.replace("\r\n", "\n")
    if path.lower().endswith(".csv"):
        try: rows = list(csv.reader(io.StringIO(t), csv.Sniffer().sniff(t[:4000], ";,\t")))
        except csv.Error: rows = [[x] for x in t.splitlines()]
        rows = [r for r in rows if any(r)]; return "\n".join(" | ".join(r) for r in rows), say("rows", len(rows))
    if os.path.basename(path) == FAQ: return t, say("questions", t.count("Q: "))
    return t, say("words", len(t.split()))

def read(path):
    """(text, how much). Problem when it cannot be used."""
    try: t, size = {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx}.get(os.path.splitext(path)[1].lower(), _text)(path)
    except Problem: raise
    except Exception: raise Problem(say("bad_file"))
    if not t.strip(): raise Problem(say("empty"))
    return t.strip(), size


_seen = {}
def items():
    """[(file name, text, how much)], the same order every time."""
    out = []
    for n in sorted(os.listdir(DIR), key=str.lower) if os.path.isdir(DIR) else []:
        p = os.path.join(DIR, n); key = (p, os.path.getmtime(p), os.path.getsize(p))
        if not n.lower().endswith(KINDS): continue
        if key not in _seen:
            try: _seen[key] = read(p)
            except Problem as e: _seen[key] = ("", str(e))
        out.append((n, *_seen[key]))
    return out

def title(name): return say("faq") if name == FAQ else name[:-4] if name.lower().endswith(".txt") else name
def sources(): return [title(n) for n, t, _ in items() if t]

def text():
    """What Claude is given: every piece with its number."""
    return "\n\n".join("[%d] %s\n%s" % (i, title(n), t) for i, (n, t) in enumerate(((n, t) for n, t, _ in items() if t), 1))

def _room(new, instead=""):
    if sum(len(t) for n, t, _ in items() if n != instead) + len(new) > LIMIT: raise Problem(say("too_long"))

def add(path):
    n = os.path.basename(path)
    if not n.lower().endswith(KINDS): raise Problem(say("bad_kind"))
    t, _ = read(path); _room(t, n); os.makedirs(DIR, exist_ok=True)
    if os.path.abspath(path) != os.path.join(DIR, n): shutil.copyfile(path, os.path.join(DIR, n))
    return n

def write(name, t):
    """A note; without a name its first line names it. Empty text removes it."""
    t = t.strip()
    if not t:
        if name: remove(name)
        return None
    if not name:
        base = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", t.splitlines()[0])[:40].strip(" .") or say("note"); name = base + ".txt"; k = 2
        while os.path.exists(os.path.join(DIR, name)) or name == FAQ: name = "%s %d.txt" % (base, k); k += 1
    _room(t, name); os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, name), "w", encoding="utf8", newline="\n") as f: f.write(t + "\n")
    return name

def remove(name):
    p = os.path.join(DIR, name)
    if os.path.exists(p): os.remove(p)


def unanswered():
    if not os.path.exists(OPEN): return []
    return list(dict.fromkeys(x.strip() for x in open(OPEN, encoding="utf8") if x.strip()))

def _keep(qs):
    with open(OPEN, "w", encoding="utf8", newline="\n") as f: f.writelines(q + "\n" for q in qs)

def not_known(q):
    q = " ".join(q.split()); qs = unanswered()
    if q not in qs: _keep(qs + [q])

def drop(q): _keep([x for x in unanswered() if x != q])

def answer(q, a):
    p = os.path.join(DIR, FAQ); old = open(p, encoding="utf8").read().strip() + "\n\n" if os.path.exists(p) else ""
    write(FAQ, old + "Q: %s\nA: %s" % (q, a.strip())); drop(q)
