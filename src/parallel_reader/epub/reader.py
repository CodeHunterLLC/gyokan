"""EPUB parser (Spec §4 Stage 1) — stdlib zipfile + lxml.

Extracts chapters -> paragraphs in spine order, preserving:
- chapter titles (first h1..h3 in the chapter, else filename)
- per-paragraph original inner HTML (faithful rendering later)
- <ruby> furigana ground truth: rb/rt pairs are extracted into a list per
  paragraph and the plain text keeps only the base text (readings stripped).

Hardened for real-world books (see tests/test_hostile_epubs.py):
- EPUB2 (OPF 2.0, NCX-only toc, .html chapters, OPF at archive root)
- namespace-less or oddly-namespaced XHTML (all tag matching is local-name)
- chapters that use leaf <div>s instead of <p> (common in commercial EPUBs)
- undefined HTML entities (&nbsp; & friends) via a pre-parse mapping
"""
from __future__ import annotations

import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from lxml import etree

NSMAP = {
    "c": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
    "x": "http://www.w3.org/1999/xhtml",
}

# Minimal HTML entity map applied before XML parsing (real EPUBs use these
# without declaring a DTD; lxml-recover would silently drop them).
_ENTITIES = {b"&nbsp;": "\u00a0".encode(), b"&mdash;": "—".encode(),
             b"&ndash;": "–".encode(), b"&hellip;": "…".encode(),
             b"&ldquo;": "“".encode(), b"&rdquo;": "”".encode(),
             b"&lsquo;": "‘".encode(), b"&rsquo;": "’".encode(),
             b"&copy;": "©".encode()}


def _pre_clean(data: bytes) -> bytes:
    for k, v in _ENTITIES.items():
        if k in data:
            data = data.replace(k, v)
    return data


def _localname(el) -> str:
    if not isinstance(el.tag, str):
        return ""
    return etree.QName(el).localname.lower()


def _iter_local(root, *names):
    wanted = set(names)
    for el in root.iter():
        if _localname(el) in wanted:
            yield el


@dataclass
class RubyAnnotation:
    base: str
    reading: str
    char_start: int   # offset of base within the paragraph plain text
    char_end: int


@dataclass
class ParsedParagraph:
    text: str                       # normalized plain text (ruby readings stripped)
    html_original: str              # original inner HTML of the <p>
    ruby: List[RubyAnnotation] = field(default_factory=list)


@dataclass
class ParsedChapter:
    title: str
    paragraphs: List[ParsedParagraph] = field(default_factory=list)


@dataclass
class ParsedBook:
    title: str
    language: str
    identifier: str
    chapters: List[ParsedChapter] = field(default_factory=list)


def _normalize(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r"[ \t\r\n]+", " ", text)
    return text.strip()


def _extract_paragraph(p_el) -> Optional[ParsedParagraph]:
    html_original = (etree.tostring(p_el, encoding="unicode", method="xml") or "").strip()
    # Build plain text walking the tree; for <ruby>, keep base text, record reading.
    parts: List[str] = []
    ruby: List[RubyAnnotation] = []
    pos = 0

    def walk(el):
        nonlocal pos
        tag = (etree.QName(el).localname.lower()
               if isinstance(el.tag, str) else "")
        if tag == "ruby":
            base_parts, reading_parts = [], []
            if el.text:
                base_parts.append(el.text)
            for child in el:
                ctag = (etree.QName(child).localname.lower()
                        if isinstance(child.tag, str) else "")
                if ctag == "rt":
                    if child.text:
                        reading_parts.append(child.text)
                elif ctag == "rp":
                    pass
                elif ctag == "rb":
                    if child.text:
                        base_parts.append(child.text)
                else:
                    if child.text:
                        base_parts.append(child.text)
                if child.tail:
                    base_parts.append(child.tail)
            base = "".join(base_parts)
            start = pos
            parts.append(base)
            pos += len(base)
            ruby.append(RubyAnnotation(base=base, reading="".join(reading_parts),
                                       char_start=start, char_end=pos))
            return
        if el.text:
            parts.append(el.text)
            pos += len(el.text)
        for child in el:
            if isinstance(child.tag, str):
                walk(child)
            if child.tail:
                parts.append(child.tail)
                pos += len(child.tail)

    if p_el.text:
        parts.append(p_el.text)
        pos += len(p_el.text)
    for child in p_el:
        if isinstance(child.tag, str):
            walk(child)
        if child.tail:
            parts.append(child.tail)
            pos += len(child.tail)

    text = "".join(parts)
    norm = _normalize(text)
    if not norm:
        return None
    # Offsets were computed on raw text; if normalization changed it, recompute
    # ruby offsets against the normalized text by searching in order.
    if norm != text:
        cursor = 0
        fixed: List[RubyAnnotation] = []
        for r in ruby:
            idx = norm.find(r.base, cursor)
            if idx >= 0:
                fixed.append(RubyAnnotation(r.base, r.reading, idx, idx + len(r.base)))
                cursor = idx + len(r.base)
        ruby = fixed
    return ParsedParagraph(text=norm, html_original=html_original, ruby=ruby)


def parse_epub(path: "Path | str") -> ParsedBook:
    with zipfile.ZipFile(str(path)) as z:
        container = etree.fromstring(z.read("META-INF/container.xml"))
        opf_path = container.find(".//c:rootfile", NSMAP).get("full-path")
        opf = etree.fromstring(z.read(opf_path))
        opf_dir = posixpath.dirname(opf_path)

        title_el = opf.find(".//dc:title", NSMAP)
        lang_el = opf.find(".//dc:language", NSMAP)
        ident_el = opf.find(".//dc:identifier", NSMAP)
        manifest = {item.get("id"): item.get("href")
                    for item in opf.findall(".//opf:manifest/opf:item", NSMAP)}
        spine_ids = [ref.get("idref")
                     for ref in opf.findall(".//opf:spine/opf:itemref", NSMAP)]

        book = ParsedBook(
            title=title_el.text if title_el is not None else "",
            language=(lang_el.text or "").lower()[:2] if lang_el is not None else "",
            identifier=ident_el.text if ident_el is not None else "",
        )
        parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True)
        for idref in spine_ids:
            href = manifest.get(idref)
            if not href:
                continue
            full = posixpath.normpath(posixpath.join(opf_dir, href))
            try:
                raw = z.read(full)
            except KeyError:
                continue                      # manifest lies; skip the item
            doc = etree.fromstring(_pre_clean(raw), parser=parser)
            if doc is None:
                continue
            title = ""
            for htag in ("h1", "h2", "h3"):
                el = next(_iter_local(doc, htag), None)
                if el is not None:
                    title = _normalize("".join(el.itertext()))
                    break
            chapter = ParsedChapter(title=title or posixpath.basename(full))
            p_els = list(_iter_local(doc, "p"))
            if not p_els:
                # div-fallback: leaf divs that carry text (no nested blocks)
                p_els = [d for d in _iter_local(doc, "div")
                         if not any(_localname(c) in ("div", "p")
                                    for c in d)
                         and _normalize("".join(d.itertext()))]
            for p_el in p_els:
                pp = _extract_paragraph(p_el)
                if pp is not None:
                    chapter.paragraphs.append(pp)
            if chapter.paragraphs:
                book.chapters.append(chapter)
        return book
