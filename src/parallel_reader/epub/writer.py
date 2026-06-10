"""Minimal EPUB3 writer (stdlib only — see docs/decisions.md re: ebooklib).

Produces valid EPUB3: stored (uncompressed) mimetype first, container.xml,
package.opf, nav.xhtml, one XHTML file per chapter. Paragraph HTML is written
verbatim (may contain <ruby> markup).
"""
from __future__ import annotations

import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List
from xml.sax.saxutils import escape

XHTML_TMPL = """<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}">
<head><title>{title}</title></head>
<body>
<section epub:type="chapter">
<h1>{title}</h1>
{paragraphs}
</section>
</body>
</html>
"""


@dataclass
class ChapterDoc:
    title: str
    paragraphs_html: List[str]  # inner HTML per paragraph (no <p> wrapper)


@dataclass
class BookDoc:
    title: str
    lang: str                   # "ja" | "en"
    author: str = "unknown"
    identifier: str = field(default_factory=lambda: "urn:uuid:" + str(uuid.uuid4()))
    chapters: List[ChapterDoc] = field(default_factory=list)


def write_epub(book: BookDoc, path: "Path | str") -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    manifest_items, spine_items, files = [], [], {}
    for i, ch in enumerate(book.chapters):
        fname = f"chapter{i + 1}.xhtml"
        paras = "\n".join(f"<p>{p}</p>" for p in ch.paragraphs_html)
        files[f"OEBPS/{fname}"] = XHTML_TMPL.format(
            lang=book.lang, title=escape(ch.title), paragraphs=paras)
        manifest_items.append(
            f'<item id="ch{i + 1}" href="{fname}" media-type="application/xhtml+xml"/>')
        spine_items.append(f'<itemref idref="ch{i + 1}"/>')

    nav_lis = "\n".join(
        f'<li><a href="chapter{i + 1}.xhtml">{escape(ch.title)}</a></li>'
        for i, ch in enumerate(book.chapters))
    files["OEBPS/nav.xhtml"] = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">'
        '<head><title>Navigation</title></head><body>'
        '<nav epub:type="toc"><h1>Contents</h1><ol>' + nav_lis + "</ol></nav>"
        "</body></html>")

    files["OEBPS/package.opf"] = f"""<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="bookid">{escape(book.identifier)}</dc:identifier>
<dc:title>{escape(book.title)}</dc:title>
<dc:language>{book.lang}</dc:language>
<dc:creator>{escape(book.author)}</dc:creator>
<meta property="dcterms:modified">2026-06-10T00:00:00Z</meta>
</metadata>
<manifest>
<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
{chr(10).join(manifest_items)}
</manifest>
<spine>
{chr(10).join(spine_items)}
</spine>
</package>
"""
    files["META-INF/container.xml"] = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/package.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles></container>')

    with zipfile.ZipFile(path, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip",
                   compress_type=zipfile.ZIP_STORED)
        for name, content in sorted(files.items()):
            z.writestr(name, content, compress_type=zipfile.ZIP_DEFLATED)
    return path
