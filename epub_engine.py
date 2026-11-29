"""EPUB tools: PDF → EPUB (reflowable text or fixed pages) and EPUB → PDF.

No Qt here (it runs in the crash-isolated worker). The only dependency is PyMuPDF, which Morphix already ships, plus
the standard library: an EPUB is just a ZIP of XHTML files, so it is written by hand.

Languages: the book language is detected from the text (Arabic, Persian, Urdu, Hebrew, Russian, Ukrainian, Greek,
Chinese, Japanese, Korean, Hindi, Bengali, Thai and the main Latin-script languages), or chosen by the user.
Right-to-left languages get ``dir="rtl"``, a right-to-left page progression and right-aligned text, so the book opens
from the right on a Kindle or any reader. Each paragraph also gets its own direction, so an English quotation inside an
Arabic book (and the reverse) reads correctly.
"""
from __future__ import annotations

import html
import re
import statistics
import unicodedata
import uuid
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# (code, name shown in the dialog) — the dialog also shows the native name
LANGUAGES = [
    ('auto', 'Detect automatically'), ('ar', 'العربية'), ('en', 'English'), ('fa', 'فارسی'), ('ur', 'اردو'),
    ('he', 'עברית'), ('fr', 'Français'), ('es', 'Español'), ('de', 'Deutsch'), ('it', 'Italiano'),
    ('pt', 'Português'), ('tr', 'Türkçe'), ('ru', 'Русский'), ('uk', 'Українська'), ('nl', 'Nederlands'),
    ('pl', 'Polski'), ('id', 'Bahasa Indonesia'), ('hi', 'हिन्दी'), ('bn', 'বাংলা'), ('zh', '中文'),
    ('ja', '日本語'), ('ko', '한국어'), ('th', 'ไทย'), ('el', 'Ελληνικά'),
]
RTL_LANGS = {'ar', 'fa', 'ur', 'he', 'ps', 'ku', 'sd', 'yi'}

_SCRIPTS = (
    ('arabic', ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))),
    ('hebrew', ((0x0590, 0x05FF), (0xFB1D, 0xFB4F))),
    ('cyrillic', ((0x0400, 0x04FF),)),
    ('greek', ((0x0370, 0x03FF),)),
    ('devanagari', ((0x0900, 0x097F),)),
    ('bengali', ((0x0980, 0x09FF),)),
    ('thai', ((0x0E00, 0x0E7F),)),
    ('hangul', ((0xAC00, 0xD7AF), (0x1100, 0x11FF))),
    ('kana', ((0x3040, 0x30FF),)),
    ('han', ((0x4E00, 0x9FFF), (0x3400, 0x4DBF))),
    ('latin', ((0x41, 0x5A), (0x61, 0x7A), (0xC0, 0x24F))),
)
_STOP = {
    'en': 'the of and to in is that it for with as was on are this be by at from or an have not but they you which',
    'fr': 'le la les des et en un une est que qui dans pour pas sur au avec ce il elle nous vous sont par plus',
    'es': 'el la los las de y en un una es que por con para no se su al lo como más pero sus le ya o',
    'de': 'der die das und ist in zu den nicht von mit sich auf für ein eine dem des auch als an er es sie',
    'it': 'il lo la i gli le di e in un una è che per con non si da su al come più ma sono del della',
    'pt': 'o a os as de e em um uma é que para com não se por mais do da dos das no na como mas ao',
    'tr': 've bir bu da de için ile çok daha olarak ne gibi en var ancak ama kadar sonra olan',
    'nl': 'de het een en van in is dat op te zijn met voor niet aan er ook als maar om bij door',
    'pl': 'i w nie na to się z do że jest jak ale po co tak za od o przez czy tylko',
    'id': 'yang dan di ke dari dalam untuk pada ini itu dengan adalah tidak akan juga atau oleh karena',
}
_STOPSETS = {k: set(v.split()) for k, v in _STOP.items()}


def _script_counts(text):
    counts = Counter()
    for ch in text:
        c = ord(ch)
        if c < 0x41:
            continue
        for name, ranges in _SCRIPTS:
            if any(a <= c <= b for a, b in ranges):
                counts[name] += 1
                break
    return counts


def detect_language(text):
    """Best guess of the language code from the text itself."""
    sample = text[:60000]
    counts = _script_counts(sample)
    if not counts:
        return 'en'
    script, n = counts.most_common(1)[0]
    total = sum(counts.values())
    if counts['kana'] > 0.05 * (counts['kana'] + counts['han'] + 1):
        return 'ja'
    if script in ('han', 'kana'):
        return 'zh' if counts['kana'] < 0.02 * (counts['han'] + 1) else 'ja'
    if script == 'hangul':
        return 'ko'
    if script == 'arabic':
        persian = sum(sample.count(c) for c in 'پچژگ')
        urdu = sum(sample.count(c) for c in 'ٹڈڑںھے')
        if urdu > 0.004 * n:
            return 'ur'
        if persian > 0.004 * n:
            return 'fa'
        return 'ar'
    if script == 'hebrew':
        return 'he'
    if script == 'cyrillic':
        return 'uk' if sum(sample.count(c) for c in 'іїєґІЇЄҐ') > 0.004 * n else 'ru'
    if script in ('greek', 'devanagari', 'bengali', 'thai'):
        return {'greek': 'el', 'devanagari': 'hi', 'bengali': 'bn', 'thai': 'th'}[script]
    if total < 20:
        return 'en'
    words = re.findall(r"[^\W\d_]+", sample.lower())[:6000]
    best, best_score = 'en', 0
    for code, stops in _STOPSETS.items():
        score = sum(1 for w in words if w in stops)
        if code == 'tr':
            score += sum(sample.count(c) for c in 'ışğİ') // 6
        if score > best_score:
            best, best_score = code, score
    return best if best_score >= 3 else 'en'


def direction_of(text):
    """'rtl' or 'ltr' from the letters of one paragraph."""
    rtl = ltr = 0
    for ch in text:
        c = ord(ch)
        if (0x0590 <= c <= 0x08FF) or (0xFB1D <= c <= 0xFDFF) or (0xFE70 <= c <= 0xFEFF):
            rtl += 1
        elif ch.isalpha():
            ltr += 1
    return 'rtl' if rtl > ltr else 'ltr'


_XML_BAD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]')
_PRESENTATION = re.compile('[ﭐ-﷿ﹰ-﻿]')


_AR = '\u0600-\u06FF\u0750-\u077F'
_LIGS = re.compile('[\ufb00-\ufb06]')


def clean_text(text):
    text = _XML_BAD.sub('', text).replace('\u00ad', '')
    if _PRESENTATION.search(text):  # Arabic presentation forms → normal letters
        text = unicodedata.normalize('NFKC', text)
    text = _LIGS.sub(lambda m: unicodedata.normalize('NFKC', m.group(0)), text)   # ﬁ ﬂ ﬀ → fi fl ff
    if re.search('[' + _AR + ']', text):
        # lam-alef ligature stored as alef + lam: "األول" → "الأول"
        text = re.sub('\u0627([\u0623\u0625\u0622\u0627])\u0644', lambda m: '\u0627\u0644' + m.group(1), text)
        # Arabic glued to Latin letters or digits: "رقم1" → "رقم 1", "كلمةEnglish" → "كلمة English"
        text = re.sub('([' + _AR + '])([A-Za-z0-9])', r'\1 \2', text)
        text = re.sub('([A-Za-z0-9])([' + _AR + '])', r'\1 \2', text)
        # a closing full stop that landed in front of the last word: "داخل .الجملة" → "داخل الجملة."
        text = re.sub('([' + _AR + ']) \\.([' + _AR + ']+)\\s*$', r'\1 \2.', text)
    return text


def _is_visual_arabic(lines):
    """Some old PDFs store Arabic left-to-right (reversed). Detect it from how Arabic words start and end."""
    forward = backward = 0
    for line in lines[:400]:
        for word in line.split():
            if len(word) < 4 or not _script_counts(word).get('arabic'):
                continue
            if word.startswith('ال') or word.startswith('وال'):
                forward += 1
            if word.endswith('لا') or word.endswith('لاو'):
                backward += 1
    return backward >= 6 and backward > 1.6 * forward


def _unvisual(line):
    """Reverse a visually ordered line back to logical order, keeping digit runs readable."""
    flipped = line[::-1]
    return re.sub(r'\d+', lambda m: m.group(0)[::-1], flipped)


# ------------------------------------------------------------------ reading the PDF
class _Block:
    __slots__ = ('kind', 'text', 'size', 'bold', 'page', 'x0', 'y0', 'x1', 'y1', 'image', 'ext', 'level', 'lines')

    def __init__(self, kind, page, bbox, **kw):
        self.kind = kind
        self.page = page
        self.x0, self.y0, self.x1, self.y1 = bbox
        self.text = kw.get('text', '')
        self.size = kw.get('size', 0)
        self.bold = kw.get('bold', False)
        self.image = kw.get('image')
        self.ext = kw.get('ext', 'png')
        self.level = 0
        self.lines = kw.get('lines', [])


def _norm_margin(text):
    return re.sub(r'\d+', '#', re.sub(r'\s+', ' ', text.strip().lower()))


def _page_blocks(page, number, ocr, dpi=220):
    """Text and picture blocks of one page, in reading order, with font information."""
    height = page.rect.height
    data = page.get_text('dict', sort=False)
    chars = sum(len(s['text'].strip()) for b in data['blocks'] if b['type'] == 0
                for ln in b['lines'] for s in ln['spans'])
    images = [b for b in data['blocks'] if b['type'] == 1]
    scanned = chars < 8 and (images or page.get_images())
    out = []
    if scanned:
        if ocr:
            from ocr_engine import _ocr_page
            text = _ocr_page(page, dpi=dpi)
            for para in re.split(r'\n\s*\n', text):
                para = ' '.join(para.split())
                if para:
                    out.append(_Block('text', number, (0, 0, 1, 1), text=para, size=11, lines=[para]))
            if out:
                return out, True
        pix = page.get_pixmap(dpi=130, alpha=False)
        out.append(_Block('image', number, (0, 0, page.rect.width, height), image=pix.tobytes('jpg', jpg_quality=78),
                          ext='jpg'))
        return out, False
    for b in data['blocks']:
        if b['type'] == 1:
            w, h = b.get('width', 0), b.get('height', 0)
            if w < 40 or h < 40:
                continue
            if w * h > 0.85 * page.rect.width * page.rect.height * 1.0 and chars > 0:
                continue  # a page background
            out.append(_Block('image', number, b['bbox'], image=b['image'], ext=b.get('ext', 'png')))
            continue
        lines, sizes, bolds, weight = [], [], [], []
        for ln in b['lines']:
            text = ''.join(s['text'] for s in ln['spans'])
            if not text.strip():
                continue
            lines.append((text, ln['bbox']))
            for s in ln['spans']:
                n = len(s['text'].strip())
                if n:
                    sizes.append((s['size'], n))
                    bolds.append((bool(s['flags'] & 16) or 'bold' in s['font'].lower(), n))
        if not lines:
            continue
        total = sum(n for _, n in sizes)
        size = sum(s * n for s, n in sizes) / total
        bold = sum(n for f, n in bolds if f) > 0.8 * total
        out.append(_Block('text', number, b['bbox'], size=size, bold=bold, lines=lines))
    return _reading_order(out, page.rect.width), False


def _reading_order(blocks, width):
    """Top to bottom; a two-column page is read one column after the other."""
    texts = [b for b in blocks if b.kind == 'text']
    if len(texts) >= 6:
        mid = width / 2
        left = [b for b in texts if b.x1 < mid + width * 0.04 and (b.x1 - b.x0) < width * 0.58]
        right = [b for b in texts if b.x0 > mid - width * 0.04 and (b.x1 - b.x0) < width * 0.58]
        if len(left) >= 3 and len(right) >= 3 and len(left) + len(right) >= 0.7 * len(texts):
            def overlaps():
                lo, hi = min(b.y0 for b in right), max(b.y1 for b in right)
                return sum(1 for b in left if lo <= (b.y0 + b.y1) / 2 <= hi) >= 2
            if overlaps():
                rest = [b for b in blocks if b not in left and b not in right]
                top = [b for b in rest if b.y1 <= min(b.y0 for b in left + right)]
                bottom = [b for b in rest if b not in top]
                key = lambda b: (round(b.y0), b.x0)
                return sorted(top, key=key) + sorted(left, key=key) + sorted(right, key=key) + sorted(bottom, key=key)
    return sorted(blocks, key=lambda b: (round(b.y0 / 3), b.x0))


def _paragraphs(block, rtl):
    """Split one text block into paragraphs using the gaps between its lines."""
    lines = block.lines
    if len(lines) == 1:
        return [lines[0][0].strip()]
    gaps = [lines[i + 1][1][1] - lines[i][1][3] for i in range(len(lines) - 1)]
    typical = statistics.median(gaps) if gaps else 0
    widths = [bb[2] - bb[0] for _, bb in lines]
    longest = max(widths) or 1
    paras, cur = [], [lines[0][0]]
    for i in range(1, len(lines)):
        prev_text = lines[i - 1][0].rstrip()
        gap = gaps[i - 1]
        short_prev = widths[i - 1] < 0.6 * longest and prev_text[-1:] in '.!?؟۔。…”"»'
        indent = (lines[i][1][0] - block.x0 > 1.2 * block.size) if not rtl else (block.x1 - lines[i][1][2] > 1.2 * block.size)
        if gap > max(typical, 0) + 0.6 * block.size or short_prev or (indent and prev_text[-1:] in '.!?؟۔。”"»'):
            paras.append(cur)
            cur = []
        cur.append(lines[i][0])
    paras.append(cur)
    return [_join_lines(p) for p in paras if p]


def _join_lines(lines):
    out = ''
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if not out:
            out = ln
        elif out.endswith('-') and len(out) > 1 and out[-2].isalpha() and ln[:1].islower():
            out = out[:-1] + ln            # a word broken at the end of the line
        else:
            out += ('' if _no_space_script(out[-1:]) and _no_space_script(ln[:1]) else ' ') + ln
    return out


def _no_space_script(ch):
    c = ord(ch) if ch else 0
    return 0x3040 <= c <= 0x30FF or 0x3400 <= c <= 0x9FFF or 0xAC00 <= c <= 0xD7AF or 0x0E00 <= c <= 0x0E7F


def _strip_margins(pages_blocks, heights):
    """Remove running headers, footers and page numbers."""
    seen = Counter()
    for blocks, h in zip(pages_blocks, heights):
        keys = set()
        for b in blocks:
            if b.kind == 'text' and (b.y1 < h * 0.09 or b.y0 > h * 0.91):
                keys.add(_norm_margin(' '.join(t for t, _ in b.lines)))
        seen.update(keys)
    limit = max(3, int(0.35 * len(pages_blocks)))
    for blocks, h in zip(pages_blocks, heights):
        keep = []
        for b in blocks:
            if b.kind == 'text' and (b.y1 < h * 0.09 or b.y0 > h * 0.91):
                text = ' '.join(t for t, _ in b.lines).strip()
                if seen[_norm_margin(text)] >= limit and len(pages_blocks) > 3:
                    continue
                if re.fullmatch(r'[\W\d_]*[\d٠-٩۰-۹]+[\W\d_]*', text) and len(text) < 12:
                    continue
            keep.append(b)
        blocks[:] = keep


def read_pdf(doc, *, ocr=False, status=None, progress=None):
    """Turn the PDF into a flat list of blocks (heading / paragraph / picture) with page numbers."""
    pages_blocks, heights, ocr_pages, image_pages = [], [], 0, 0
    for i, page in enumerate(doc):
        blocks, used_ocr = _page_blocks(page, i, ocr)
        ocr_pages += 1 if used_ocr else 0
        image_pages += 1 if (len(blocks) == 1 and blocks[0].kind == 'image' and blocks[0].x1 == page.rect.width) else 0
        pages_blocks.append(blocks)
        heights.append(page.rect.height)
        if progress:
            progress(round(10 + 55 * (i + 1) / len(doc)))
    _strip_margins(pages_blocks, heights)
    all_blocks = [b for blocks in pages_blocks for b in blocks]
    text_blocks = [b for b in all_blocks if b.kind == 'text' and b.size]
    sample_lines = [t for b in text_blocks for t, _ in b.lines]
    visual = _is_visual_arabic(sample_lines)
    weights = Counter()
    for b in text_blocks:
        weights[round(b.size, 1)] += sum(len(t) for t, _ in b.lines)
    body = weights.most_common(1)[0][0] if weights else 11
    sizes = sorted({round(b.size, 1) for b in text_blocks if b.size >= body * 1.12 and sum(len(t) for t, _ in b.lines) < 140},
                   reverse=True)
    heading_blocks = sum(1 for b in text_blocks if round(b.size, 1) in sizes)
    bold_headings = heading_blocks < 0.12 * max(1, len(text_blocks))
    rtl_hint = False
    flat = []
    for b in all_blocks:
        if b.kind == 'image':
            flat.append(b)
            continue
        if b.size == 11 and b.x1 == 1 and b.y1 == 1:      # OCR paragraph
            b.text = clean_text(b.lines[0] if isinstance(b.lines[0], str) else b.lines[0][0])
            flat.append(b)
            continue
        lines = [(clean_text(_unvisual(t) if visual and _script_counts(t).get('arabic') else t), bb) for t, bb in b.lines]
        b.lines = lines
        joined = ' '.join(t for t, _ in lines)
        rtl = direction_of(joined) == 'rtl'
        total_chars = sum(len(t) for t, _ in lines)
        level = 0
        if round(b.size, 1) in sizes and total_chars < 140:
            level = min(3, sizes.index(round(b.size, 1)) + 1)
        elif bold_headings and b.bold and len(lines) <= 2 and 2 < total_chars < 70 and not joined.rstrip().endswith(('.', '،', ',')):
            level = 3
        if level:
            h = _Block('text', b.page, (b.x0, b.y0, b.x1, b.y1), text=' '.join(joined.split()), size=b.size)
            h.level = level
            flat.append(h)
            continue
        for para in _paragraphs(b, rtl):
            para = clean_text(' '.join(para.split()))
            if para:
                flat.append(_Block('text', b.page, (b.x0, b.y0, b.x1, b.y1), text=para, size=b.size))
    # lines that the PDF stored as separate blocks but belong to one paragraph
    glued = []
    for b in flat:
        prev = glued[-1] if glued else None
        if (prev and prev.kind == 'text' and b.kind == 'text' and not prev.level and not b.level and prev.page == b.page
                and abs(prev.size - b.size) < 0.6 and 0 <= b.y0 - prev.y1 < 0.55 * b.size and b.y0 > prev.y0
                and prev.text[-1:] not in '.!?؟۔。…”"»:'):
            prev.text = _join_lines([prev.text, b.text])
            prev.y1 = b.y1
            continue
        glued.append(b)
    flat = glued
    # merge a paragraph that continues across a page break (it ended without punctuation)
    merged = []
    for b in flat:
        prev = merged[-1] if merged else None
        if (prev and prev.kind == 'text' and not prev.level and b.kind == 'text' and not b.level and b.page == prev.page + 1
                and prev.text[-1:] not in '.!?:؟۔。…”"»)' and b.text[:1].islower()):
            prev.text = _join_lines([prev.text, b.text])
            prev.page = b.page
            continue
        merged.append(b)
    if status and ocr_pages:
        status(f'Text recognized on {ocr_pages} scanned page(s). Check the result: OCR can make mistakes.')
    if status and image_pages and not ocr:
        status(f'{image_pages} scanned page(s) were kept as pictures. Turn on text recognition to get readable text.')
    return merged


# ------------------------------------------------------------------ writing the EPUB
CSS = """\
html { font-size: 100%; }
body { margin: 0; padding: 0 0.4em; line-height: 1.55; text-align: justify; hyphens: auto; -webkit-hyphens: auto; }
body.rtl { direction: rtl; text-align: justify; hyphens: none; -webkit-hyphens: none; }
p { margin: 0 0 0.85em 0; orphans: 2; widows: 2; }
p.rtl { direction: rtl; text-align: right; }
p.ltr { direction: ltr; text-align: left; }
body.rtl p.ltr { text-align: left; }
h1, h2, h3 { text-align: start; line-height: 1.25; page-break-after: avoid; break-after: avoid; margin: 1.2em 0 0.6em 0; }
h1 { font-size: 1.7em; margin-top: 2em; }
h2 { font-size: 1.35em; }
h3 { font-size: 1.12em; }
h1.rtl, h2.rtl, h3.rtl { direction: rtl; text-align: right; }
h1.ltr, h2.ltr, h3.ltr { direction: ltr; text-align: left; }
figure { margin: 1em 0; text-align: center; page-break-inside: avoid; }
img { max-width: 100%; height: auto; }
div.cover { text-align: center; margin: 0; padding: 0; }
div.cover img { max-height: 100%; }
"""

_MEDIA = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'gif': 'image/gif', 'svg': 'image/svg+xml'}


def _esc(text):
    return html.escape(text, quote=True)


def _xhtml(lang, rtl, title, body, cls=''):
    direction = ' dir="rtl"' if rtl else ''
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="{lang}" '
            f'xml:lang="{lang}"{direction}>\n<head><meta charset="utf-8"/><title>{_esc(title)}</title>'
            '<link rel="stylesheet" type="text/css" href="style.css"/></head>\n'
            f'<body class="{cls}">\n{body}</body>\n</html>\n')


def _normalize_image(data, ext):
    """EPUB readers handle jpg, png, gif, svg. Anything else (jp2, tiff, bmp…) is converted to PNG/JPG."""
    ext = (ext or 'png').lower().replace('jpeg', 'jpg')
    if ext in ('jpg', 'png', 'gif'):
        return data, ext
    import pymupdf as fitz
    pix = fitz.Pixmap(data)
    if pix.n - pix.alpha >= 4:
        pix = fitz.Pixmap(fitz.csRGB, pix)
    return pix.tobytes('png'), 'png'


def _chapters(blocks, doc, title):
    """Split the flat list into chapters: by the PDF outline, else by top headings, else every ~12 pages."""
    toc = [t for t in doc.get_toc(simple=True) if t[0] == 1 and t[2] >= 1] if doc.is_pdf else []
    starts = []
    if len(toc) >= 2:
        for _, name, page in toc:
            if not starts or page - 1 > starts[-1][0]:
                starts.append((page - 1, ' '.join(clean_text(name).split()) or title))
        chapters, idx = [], 0
        buckets = [[] for _ in starts]
        pre = []
        for b in blocks:
            k = -1
            for j, (p, _) in enumerate(starts):
                if b.page >= p:
                    k = j
            (buckets[k] if k >= 0 else pre).append(b)
        if pre:
            chapters.append((title, pre))
        chapters += [(starts[j][1], buckets[j]) for j in range(len(starts))]
        return [(t, c) for t, c in chapters if c]
    tops = [i for i, b in enumerate(blocks) if b.kind == 'text' and b.level == 1]
    if 2 <= len(tops) <= 300:
        chapters = []
        if tops[0] > 0:
            chapters.append((title, blocks[:tops[0]]))
        for n, i in enumerate(tops):
            end = tops[n + 1] if n + 1 < len(tops) else len(blocks)
            chapters.append((blocks[i].text, blocks[i:end]))
        return [(t, c) for t, c in chapters if c]
    chapters, size = [], 12
    last = max((b.page for b in blocks), default=0)
    for p in range(0, last + 1, size):
        part = [b for b in blocks if p <= b.page < p + size]
        if part:
            first = next((b.text for b in part if b.kind == 'text' and b.level), None)
            chapters.append((first or (title if p == 0 else f'{title} · {p // size + 1}'), part))
    return chapters or [(title, blocks)]


def _fixed_pages(doc, status, progress, dpi=150):
    pages = []
    for i, page in enumerate(doc):
        zoom = dpi / 72
        width = min(1400, int(page.rect.width * zoom))
        scale = width / page.rect.width
        import pymupdf as fitz
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        pages.append((pix.tobytes('jpg', jpg_quality=80), pix.width, pix.height))
        if progress:
            progress(round(10 + 70 * (i + 1) / len(doc)))
    return pages


def build_epub(dest, *, title, author, lang, chapters=None, fixed=None, cover=None, language_rtl=None):
    """Write the EPUB. ``chapters``: [(title, [blocks])] for a reflowable book, ``fixed``: [(jpg, w, h)] for pages."""
    rtl = (lang in RTL_LANGS) if language_rtl is None else language_rtl
    book_id = 'urn:uuid:' + str(uuid.uuid4())
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    manifest, spine, files, toc_entries, n_img = [], [], {}, [], [0]

    def add_image(data, ext):
        n_img[0] += 1
        data, ext = _normalize_image(data, ext)
        name = f'images/img{n_img[0]:04d}.{ext}'
        files['OEBPS/' + name] = data
        manifest.append(f'<item id="img{n_img[0]:04d}" href="{name}" media-type="{_MEDIA[ext]}"/>')
        return name, f'img{n_img[0]:04d}'

    cover_id = None
    if cover:
        name, cover_id = add_image(cover, 'jpg')
        manifest[-1] = manifest[-1].replace('/>', ' properties="cover-image"/>')
        files['OEBPS/cover.xhtml'] = _xhtml(lang, rtl, title, f'<div class="cover"><img src="{name}" alt="{_esc(title)}"/></div>\n', 'cover')
        manifest.append('<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/>')
        spine.append('<itemref idref="cover" linear="yes"/>')
    if fixed:
        for i, (data, w, h) in enumerate(fixed, 1):
            name, _ = add_image(data, 'jpg')
            page_name = f'page{i:04d}.xhtml'
            body = (f'<div style="margin:0;padding:0;width:{w}px;height:{h}px"><img src="{name}" alt="" width="{w}" height="{h}" '
                    f'style="display:block;width:{w}px;height:{h}px"/></div>\n')
            files['OEBPS/' + page_name] = (
                '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
                f'<html xmlns="http://www.w3.org/1999/xhtml" lang="{lang}" xml:lang="{lang}"><head><meta charset="utf-8"/>'
                f'<meta name="viewport" content="width={w}, height={h}"/><title>{_esc(title)} · {i}</title></head>'
                f'<body style="margin:0;padding:0">\n{body}</body>\n</html>\n')
            manifest.append(f'<item id="page{i:04d}" href="{page_name}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="page{i:04d}"/>')
            toc_entries.append((f'{title} · {i}' if i > 1 else title, page_name, 1))
    else:
        for n, (ctitle, blocks) in enumerate(chapters, 1):
            parts, subs = [], []
            has_heading = bool(blocks and blocks[0].kind == 'text' and blocks[0].level)
            if not has_heading:
                parts.append(f'<h1 class="{direction_of(ctitle)}" id="c{n}">{_esc(ctitle)}</h1>')
            for k, b in enumerate(blocks):
                if b.kind == 'image':
                    name, _ = add_image(b.image, b.ext)
                    parts.append(f'<figure><img src="{name}" alt=""/></figure>')
                elif b.level:
                    d = direction_of(b.text)
                    ident = f'c{n}' if (k == 0) else f'c{n}h{k}'
                    parts.append(f'<h{b.level} class="{d}" id="{ident}">{_esc(b.text)}</h{b.level}>')
                    if k and b.level <= 2:
                        subs.append((b.text, ident))
                else:
                    parts.append(f'<p class="{direction_of(b.text)}">{_esc(b.text)}</p>')
            page = f'ch{n:03d}.xhtml'
            files['OEBPS/' + page] = _xhtml(lang, rtl, ctitle, '\n'.join(parts) + '\n', 'rtl' if rtl else '')
            manifest.append(f'<item id="ch{n:03d}" href="{page}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="ch{n:03d}"/>')
            toc_entries.append((ctitle, page, 1))
            for text, ident in subs:
                toc_entries.append((text, f'{page}#{ident}', 2))
    # navigation (EPUB 3) and the old NCX (older Kindle and readers)
    nav_items, depth = [], 0
    li = ''
    for text, href, level in toc_entries:
        li += f'<li><a href="{_esc(href)}">{_esc(text)}</a></li>\n' if level == 1 else ''
    nav_body = (f'<nav epub:type="toc" id="toc"><h1>{_esc("Contents" if lang not in ("ar", "fa", "ur") else "المحتويات")}</h1>\n<ol>\n{li}</ol></nav>\n')
    files['OEBPS/nav.xhtml'] = _xhtml(lang, rtl, title, nav_body, 'rtl' if rtl else '')
    manifest.append('<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>')
    nav_points = ''.join(
        f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{_esc(t)}</text></navLabel><content src="{_esc(h)}"/></navPoint>\n'
        for i, (t, h, lv) in enumerate(toc_entries, 1))
    files['OEBPS/toc.ncx'] = ('<?xml version="1.0" encoding="utf-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
                              f'<head><meta name="dtb:uid" content="{book_id}"/><meta name="dtb:depth" content="1"/></head>'
                              f'<docTitle><text>{_esc(title)}</text></docTitle><navMap>\n{nav_points}</navMap></ncx>\n')
    manifest.append('<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>')
    files['OEBPS/style.css'] = CSS
    manifest.append('<item id="css" href="style.css" media-type="text/css"/>')
    fixed_meta = ('<meta property="rendition:layout">pre-paginated</meta><meta property="rendition:orientation">auto</meta>'
                  '<meta property="rendition:spread">none</meta>') if fixed else ''
    cover_meta = f'<meta name="cover" content="{cover_id}"/>' if cover_id else ''
    opf = ('<?xml version="1.0" encoding="utf-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" '
           f'xml:lang="{lang}">\n<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f'<dc:identifier id="bookid">{book_id}</dc:identifier><dc:title>{_esc(title)}</dc:title>'
           f'<dc:creator>{_esc(author or "Unknown")}</dc:creator><dc:language>{lang}</dc:language>'
           f'<meta property="dcterms:modified">{now}</meta>{fixed_meta}{cover_meta}</metadata>\n'
           f'<manifest>\n{chr(10).join(manifest)}\n</manifest>\n'
           f'<spine toc="ncx"{" page-progression-direction=" + chr(34) + "rtl" + chr(34) if rtl else ""}>\n{chr(10).join(spine)}\n</spine>\n</package>\n')
    files['OEBPS/content.opf'] = opf
    container = ('<?xml version="1.0" encoding="utf-8"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>\n')
    with zipfile.ZipFile(dest, 'w') as z:
        z.writestr(zipfile.ZipInfo('mimetype'), 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', container, compress_type=zipfile.ZIP_DEFLATED)
        for name, data in files.items():
            z.writestr(name, data, compress_type=zipfile.ZIP_STORED if name.endswith(('.jpg', '.png', '.gif')) else zipfile.ZIP_DEFLATED)
    return dest


def pdf_to_epub(paths, out_dir, progress=None, *, language='auto', mode='reflow', title='', author='', ocr=False,
                cover=True, status=None):
    """PDF → EPUB. mode 'reflow' (readable text, best for Kindle) or 'fixed' (each page as a picture)."""
    import pymupdf as fitz
    from core_ops import unique_path
    outputs = []
    for index, src in enumerate(paths):
        src = Path(src)
        base = lambda v, a, b: round(index * 100 / len(paths) + (v / 100) * (100 / len(paths)))
        step = (lambda v: progress(base(v, 0, 0))) if progress else None
        with fitz.open(src) as doc:
            if doc.needs_pass:
                raise RuntimeError(f'Password-protected PDF: {src.name}')
            if not doc.is_pdf:
                raise RuntimeError(f'Not a PDF: {src.name}')
            meta = doc.metadata or {}
            book_title = (title if len(paths) == 1 and title.strip() else '') or (meta.get('title') or '').strip() or src.stem
            book_author = (author if len(paths) == 1 and author.strip() else '') or (meta.get('author') or '').strip()
            cover_bytes = None
            if cover and len(doc):
                cover_bytes = doc[0].get_pixmap(dpi=110, alpha=False).tobytes('jpg', jpg_quality=80)
            dest = unique_path(out_dir, src.stem + '.epub')
            if mode == 'fixed':
                text = ' '.join(page.get_text('text')[:3000] for page in list(doc)[:12])
                lang = detect_language(text) if language == 'auto' else language
                pages = _fixed_pages(doc, status, step)
                build_epub(dest, title=book_title, author=book_author, lang=lang, fixed=pages, cover=None if True else cover_bytes)
            else:
                blocks = read_pdf(doc, ocr=ocr, status=status, progress=step)
                body_text = ' '.join(b.text for b in blocks if b.kind == 'text')
                if not body_text.strip() and not any(b.kind == 'image' for b in blocks):
                    raise RuntimeError(f'No text found in {src.name}. Turn on text recognition for scanned books.')
                lang = detect_language(body_text) if language == 'auto' else language
                chapters = _chapters(blocks, doc, book_title)
                build_epub(dest, title=book_title, author=book_author, lang=lang, chapters=chapters, cover=cover_bytes)
        outputs.append(dest)
        if progress:
            progress(round((index + 1) * 100 / len(paths)))
    return outputs


# ------------------------------------------------------------------ EPUB → PDF
PAGE_SIZES = {'a5': (419.5, 595.3), 'a4': (595.3, 841.9), 'letter': (612, 792), 'kindle': (324, 432)}


def epub_to_pdf(paths, out_dir, progress=None, *, page='a5', font_size=12, status=None):
    """EPUB → PDF with the book's table of contents kept as PDF bookmarks."""
    import pymupdf as fitz
    from core_ops import unique_path
    width, height = PAGE_SIZES.get(page, PAGE_SIZES['a5'])
    outputs = []
    for index, src in enumerate(paths):
        src = Path(src)
        with fitz.open(src) as book:
            if book.needs_pass:
                raise RuntimeError(f'Protected book (DRM): {src.name}')
            book.layout(width=width, height=height, fontsize=font_size)
            toc = book.get_toc()
            data = book.convert_to_pdf()
        pdf = fitz.open('pdf', data)
        try:
            if toc:
                pdf.set_toc(toc)
            meta = {k: v for k, v in (book.metadata or {}).items() if v and k in ('title', 'author', 'subject')} if False else {}
            dest = unique_path(out_dir, src.stem + '.pdf')
            pdf.save(str(dest), garbage=3, deflate=True)
        finally:
            pdf.close()
        outputs.append(dest)
        if progress:
            progress(round((index + 1) * 100 / len(paths)))
    return outputs


def images_to_epub(paths, out_dir, progress=None, *, language='auto', mode='fixed', title='', author='', ocr=False,
                   status=None):
    """Several pictures (or PDFs) in the chosen order → ONE EPUB. With text recognition the pages become readable text."""
    import tempfile
    from core_ops import unique_path
    from pdf_merge import merge_documents
    doc = merge_documents([str(p) for p in paths], None)
    first = Path(paths[0])
    name = (title.strip() if title and title.strip() else first.stem + ('_book' if len(paths) > 1 else ''))
    with tempfile.TemporaryDirectory() as tmp:
        merged = Path(tmp) / (name + '.pdf')
        try:
            doc.save(str(merged), garbage=3, deflate=True)
        finally:
            doc.close()
        made = pdf_to_epub([merged], tmp, progress, language=language, mode='reflow' if ocr else mode, title=name,
                           author=author, ocr=ocr, cover=True, status=status)
        dest = unique_path(out_dir, name + '.epub')
        Path(made[0]).replace(dest) if Path(made[0]).parent == Path(dest).parent else dest.write_bytes(Path(made[0]).read_bytes())
    return [dest]
