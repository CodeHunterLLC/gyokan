#!/usr/bin/env python3
"""Build deliberately-messy EPUB fixtures (testdata/hostile/) modeling the
real-world weirdness commercial books ship with. Committed; regenerate with
this script after parser changes."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "testdata" / "hostile"
OUT.mkdir(parents=True, exist_ok=True)


def write(path, files, mimetype_first=True):
    with zipfile.ZipFile(path, "w") as z:
        if mimetype_first:
            z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip",
                       compress_type=zipfile.ZIP_STORED)
        for name, content in files.items():
            z.writestr(name, content)


# --- 1. EPUB2: OPF at root, NCX toc, .html chapters, &nbsp;, no nav --------
write(OUT / "epub2_ncx.epub", {
    "META-INF/container.xml": """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="content.opf"
 media-type="application/oebps-package+xml"/></rootfiles></container>""",
    "content.opf": """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="id">hostile-epub2</dc:identifier>
<dc:title>Hostile EPUB2</dc:title><dc:language>en</dc:language>
</metadata>
<manifest>
<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
<item id="c1" href="text/ch1.html" media-type="application/xhtml+xml"/>
<item id="c2" href="text/ch2.html" media-type="application/xhtml+xml"/>
<item id="missing" href="text/ghost.html" media-type="application/xhtml+xml"/>
</manifest>
<spine toc="ncx"><itemref idref="c1"/><itemref idref="missing"/>
<itemref idref="c2"/></spine>
</package>""",
    "toc.ncx": """<?xml version="1.0"?>
<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">
<navMap><navPoint id="n1"><navLabel><text>One</text></navLabel>
<content src="text/ch1.html"/></navPoint></navMap></ncx>""",
    "text/ch1.html": """<html><head><title>One</title></head><body>
<h2>Chapter&nbsp;One</h2>
<p>First paragraph&nbsp;&mdash; with entities&hellip;</p>
<p>Second paragraph.</p>
</body></html>""",
    "text/ch2.html": """<html><body>
<h3>Chapter Two</h3>
<p>Another paragraph here.</p>
</body></html>""",
})

# --- 2. div-based paragraphs (no <p> at all), nested inline spans ----------
write(OUT / "divs_no_p.epub", {
    "META-INF/container.xml": """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/package.opf"
 media-type="application/oebps-package+xml"/></rootfiles></container>""",
    "OEBPS/package.opf": """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="id">hostile-divs</dc:identifier>
<dc:title>ディヴの本</dc:title><dc:language>ja</dc:language>
<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
</metadata>
<manifest>
<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
<item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
</manifest>
<spine><itemref idref="c1"/></spine></package>""",
    "OEBPS/nav.xhtml": """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body><nav epub:type="toc"><ol><li><a href="ch1.xhtml">一</a></li></ol></nav>
</body></html>""",
    "OEBPS/ch1.xhtml": """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml"><body>
<div class="main">
<h1>第一章</h1>
<div class="para">星野ハルカは<span class="em">星見高校</span>の二年生だ。</div>
<div class="para">「おはよう、<em>ハルカ</em>！」</div>
<div class="decoration"></div>
<div class="para">教室はいつもより騒がしかった。</div>
</div>
</body></html>""",
})

# --- 3. messy ruby: rb + rp brackets, ruby inside spans ---------------------
write(OUT / "messy_ruby.epub", {
    "META-INF/container.xml": """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="OEBPS/package.opf"
 media-type="application/oebps-package+xml"/></rootfiles></container>""",
    "OEBPS/package.opf": """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="id">hostile-ruby</dc:identifier>
<dc:title>ルビの本</dc:title><dc:language>ja</dc:language>
<meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>
</metadata>
<manifest>
<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
<item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/>
</manifest>
<spine><itemref idref="c1"/></spine></package>""",
    "OEBPS/nav.xhtml": """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">
<body><nav epub:type="toc"><ol><li><a href="ch1.xhtml">一</a></li></ol></nav>
</body></html>""",
    "OEBPS/ch1.xhtml": """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml"><body>
<h1>第一章</h1>
<p><span class="line"><ruby><rb>望遠鏡</rb><rp>（</rp><rt>ぼうえんきょう</rt>\
<rp>）</rp></ruby>を見た。</span></p>
<p>彼は<ruby>月島<rt>つきしま</rt></ruby>レンと<ruby><rb>言</rb>\
<rp>（</rp><rt>い</rt><rp>）</rp></ruby>った。</p>
</body></html>""",
})

print(f"wrote 3 hostile EPUBs to {OUT}")
