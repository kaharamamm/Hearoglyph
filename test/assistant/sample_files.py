"""Small real files (made up shop) for the tests: Word, Excel with a date and a formula, csv in the old Turkish code page, PDF."""
import os, zipfile
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'; S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
def make(d):
    os.makedirs(d, exist_ok=True); p = lambda t: "<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % t
    with zipfile.ZipFile(d + "/iade-kosullari.docx", "w") as z:
        z.writestr("word/document.xml", '<w:document %s><w:body>%s%s<w:tbl><w:tr><w:tc>%s</w:tc><w:tc>%s</w:tc></w:tr></w:tbl></w:body></w:document>' % (W,
            p("Ürünler teslimden sonra 14 gün içinde ücretsiz iade edilir."), p("İade parası 3 iş günü içinde karta döner."), p("Kargo süresi"), p("2 iş günü")))
    with zipfile.ZipFile(d + "/urunler-ve-fiyatlar.xlsx", "w") as z:
        z.writestr("xl/workbook.xml", '<workbook %s xmlns:r="%s"><sheets><sheet name="Ürünler" sheetId="1" r:id="rId1"/></sheets></workbook>' % (S, R))
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/styles.xml", '<styleSheet %s><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>' % S)
        z.writestr("xl/sharedStrings.xml", '<sst %s>%s</sst>' % (S, "".join("<si><t>%s</t></si>" % t for t in ("Ürün", "Fiyat (TL)", "Stok tarihi", "Mavi lamba", "Ahşap raf"))))
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet %s><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c></row>'
            '<row r="2"><c r="A2" t="s"><v>3</v></c><c r="B2"><v>450</v></c><c r="C2" s="1"><v>46400</v></c></row><row r="3"><c r="A3" t="s"><v>4</v></c><c r="B3"><f>B2*2</f><v>900</v></c></row></sheetData></worksheet>' % S)
    open(d + "/subeler.csv", "wb").write("Şehir;Açılış\nİzmir;09:00\nMuğla;10:00\n".encode("cp1254"))
    b = b"BT /F1 12 Tf 50 700 Td (Garanti suresi iki yildir.) Tj ET"; objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>", b"<</Length %d>>stream\n%s\nendstream" % (len(b), b), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out = b"%PDF-1.4\n"; at = []
    for i, o in enumerate(objs, 1): at.append(len(out)); out += b"%d 0 obj%s endobj\n" % (i, o)
    x = len(out); out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % x
    open(d + "/garanti şartları.pdf", "wb").write(out)
