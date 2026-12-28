"""Reading files, notes, answers and limits, in an empty folder: knowledge.py <folder>"""
import os, sys; ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import os, sys
import sample_files; from hearoglyph.assistant import knowledge as B, words; words.language = 'tr'
S = sys.argv[1]; B.DIR, B.OPEN = S + "/knowledge", S + "/unanswered.txt"; sample_files.make(S + "/asil")
for n in os.listdir(S + "/asil"): B.add(S + "/asil/" + n)
t = {n: (x, y) for n, x, y in B.items()}; print({n: v[1] for n, v in t.items()})
assert "14 gün içinde ücretsiz" in t["iade-kosullari.docx"][0] and "Kargo süresi | 2 iş günü" in t["iade-kosullari.docx"][0]
assert "Mavi lamba | 450 | 13.01.2027" in t["urunler-ve-fiyatlar.xlsx"][0] and "Ahşap raf | 900" in t["urunler-ve-fiyatlar.xlsx"][0], t["urunler-ve-fiyatlar.xlsx"]
assert "İzmir | 09:00" in t["subeler.csv"][0] and "Garanti suresi iki yildir" in t["garanti şartları.pdf"][0] and t["garanti şartları.pdf"][1] == "1 sayfa"
B.not_known("Taksit  var mı?"); B.not_known("Taksit var mı?"); assert B.unanswered() == ["Taksit var mı?"]
B.answer("Taksit var mı?", "Üç taksit."); B.not_known("Kaçta?"); B.answer("Kaçta?", "Dokuzda."); assert not B.unanswered() and dict((n, s) for n, _, s in B.items())[B.FAQ] == "2 soru"
n = B.write(None, "Kapıda ödeme: yok\nikinci"); assert n == "Kapıda ödeme yok.txt"; assert B.write(None, "Kapıda ödeme: yok") == "Kapıda ödeme yok 2.txt"; B.write(n, ""); assert n not in [x[0] for x in B.items()]
def fails(f, *a):
    try: f(*a)
    except B.Problem as e: return str(e)
    raise AssertionError("gecti")
open(S + "/bos.txt", "w").close(); open(S + "/bozuk.xlsx", "w").write("x"); open(S + "/bozuk.pdf", "w").write("x"); open(S + "/uzun.txt", "w").write("a" * 200_000)
print([fails(B.add, S + "/" + f) for f in ("bos.txt", "bozuk.xlsx", "bozuk.pdf", "uzun.txt", "x.exe")]); assert B.text().startswith("[1] ")
print("knowledge ok")
