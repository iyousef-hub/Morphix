"""Offline Arabic/English OCR for PDFs via the native PyMuPDF OCR backend.

The traineddata files in assets/tessdata are redistributed under Apache-2.0.
OCR is enabled per-page where text is absent, preserving text on born-digital pages.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _resource_roots():
    root = Path(__file__).resolve().parent
    yield root / 'assets' / 'tessdata'
    # PyInstaller --onedir, including macOS .app layouts
    if getattr(sys, '_MEIPASS', None):
        yield Path(sys._MEIPASS) / 'assets' / 'tessdata'
    if sys.platform == 'darwin':
        exe = Path(sys.executable).resolve()
        yield exe.parent.parent / 'Resources' / 'assets' / 'tessdata'
    for candidate in ('TESSDATA_PREFIX', 'MORPHIX_TESSDATA'):
        value = os.getenv(candidate)
        if value:
            yield Path(value)
    yield Path('/usr/share/tesseract-ocr/5/tessdata')


def find_tessdata():
    """Return a directory containing *both* eng and ara model files, or None."""
    for directory in _resource_roots():
        if all((directory / f'{lang}.traineddata').is_file() for lang in ('ara', 'eng')):
            return directory
    return None


# ------------------------------------------------------------------ picture preparation
_AR_RE = '\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF'
MAX_SIDE = 3400          # larger pictures are shrunk: no gain in accuracy, much slower
MIN_SIDE = 1900          # smaller pictures are enlarged: Tesseract reads best near 300 dpi


def _deskew_angle(gray):
    """Angle in degrees (-8…8) that makes the text lines horizontal, from the projection profile."""
    import cv2
    import numpy as np
    h, w = gray.shape
    s = 900.0 / max(h, w)
    small = cv2.resize(gray, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else gray
    ink = cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    if cv2.countNonZero(ink) < 0.002 * ink.size:
        return 0.0
    sh, sw = ink.shape
    center = (sw / 2, sh / 2)

    def score(angle):
        m = cv2.getRotationMatrix2D(center, angle, 1.0)
        rot = cv2.warpAffine(ink, m, (sw, sh), flags=cv2.INTER_NEAREST)
        profile = rot.sum(axis=1).astype('float64')
        return float(np.var(np.diff(profile)))

    best = max(np.arange(-8, 8.01, 1.0), key=score)
    best = max(np.arange(best - 0.9, best + 0.91, 0.3), key=score)
    return 0.0 if abs(best) < 0.25 else float(best)


def prepare_image(rgb, *, geometric=True, binarize=False, pad=True):
    """Make a photo or scan easier to read: right size, even light, no noise, straight lines.

    Returns a grey image (uint8). With ``binarize`` the page is pure black on white.
    ``geometric=False`` keeps the picture's shape (no rotation), for a searchable PDF layer.
    """
    import cv2
    import numpy as np
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY) if rgb.ndim == 3 else rgb.copy()
    h, w = gray.shape
    longest = max(h, w)
    if longest < MIN_SIDE:
        f = min(2.5, MIN_SIDE / longest)
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    elif longest > MAX_SIDE:
        f = MAX_SIDE / longest
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    # shadows and uneven light: divide out the paper
    k = max(15, (min(gray.shape) // 18) | 1)
    bg = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    bg = cv2.GaussianBlur(bg, (0, 0), k / 3)
    flat = np.clip(gray.astype('float32') / np.maximum(bg.astype('float32'), 1) * 255, 0, 255).astype('uint8')
    # noise: stronger for photos, none for clean scans
    noise = float(np.std(flat.astype('float32') - cv2.GaussianBlur(flat, (0, 0), 1.2).astype('float32')))
    if noise > 3.0:
        flat = cv2.fastNlMeansDenoising(flat, None, h=min(14, 4 + noise), templateWindowSize=5, searchWindowSize=15)
    lo, hi = np.percentile(flat, (1, 99))
    if hi - lo > 20:
        flat = np.clip((flat.astype('float32') - lo) * (255.0 / (hi - lo)), 0, 255).astype('uint8')
    if geometric:
        angle = _deskew_angle(flat)
        if angle:
            hh, ww = flat.shape
            m = cv2.getRotationMatrix2D((ww / 2, hh / 2), angle, 1.0)
            flat = cv2.warpAffine(flat, m, (ww, hh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    # Tesseract reads best when a line of text is about 36 px tall: shrink big print, enlarge small print
    try:
        bands, _ = _line_bands(flat)
        if bands:
            heights = sorted(b - a for a, b in bands)
            typical = heights[len(heights) // 2]
            if typical and not 28 <= typical <= 46:
                f = max(0.35, min(3.0, 36.0 / typical))
                flat = cv2.resize(flat, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
    except Exception:
        pass
    if binarize:
        block = max(25, (min(flat.shape) // 28) | 1)
        flat = cv2.adaptiveThreshold(flat, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, 14)
    # a white margin helps Tesseract with text that touches the edge
    if not pad:
        return flat
    margin = max(20, min(flat.shape) // 40)
    return cv2.copyMakeBorder(flat, margin, margin, margin, margin, cv2.BORDER_CONSTANT, value=255)


# ------------------------------------------------------------------ reading order and Arabic fixes
_COMMON_AR = set('في من على إلى الى عن أن ان هذا هذه ذلك التي الذي ما لا مع كل بين أو او قد كان ثم حتى إن عند هو هي'.split())
_COMMON_REV = {w[::-1] for w in _COMMON_AR}


def _is_arabic_word(word):
    import re
    return bool(re.fullmatch('[' + _AR_RE + ']+', word.strip('.,:;!?()[]«»"\'،؛؟')) ) if word else False


_BIGRAMS = None


def _bigram_model():
    """Letter-pair counts from the Arabic text that ships with Morphix (positions: ^ start, $ end)."""
    global _BIGRAMS
    if _BIGRAMS is None:
        from collections import Counter
        counts, total = Counter(), 0
        try:
            from i18n_ar import AR
            text = ' '.join(AR.values())
        except Exception:
            text = ''
        for word in text.split():
            w = ''.join(c for c in word if '\u0621' <= c <= '\u064A')
            if len(w) < 2:
                continue
            w = '^' + w + '$'
            for x, y in zip(w, w[1:]):
                counts[x + y] += 1
                total += 1
        _BIGRAMS = (counts, max(total, 1))
    return _BIGRAMS


def _bigram_logp(w):
    import math
    counts, total = _bigram_model()
    w = '^' + w + '$'
    return sum(math.log((counts.get(x + y, 0) + 0.5) / total) for x, y in zip(w, w[1:]))


def _word_score(word):
    """Positive when an Arabic word looks written forwards, negative when it looks reversed."""
    w = ''.join(c for c in word if '\u0621' <= c <= '\u064A')
    if len(w) < 2:
        return 0
    score = 0
    if w in _COMMON_AR:
        score += 3
    if w in _COMMON_REV:
        score -= 3
    if len(w) >= 3:
        diff = _bigram_logp(w) - _bigram_logp(w[::-1])
        score += max(-4.0, min(4.0, diff / 2.0))
    return score


def _fix_reversed_line(tokens, page_bias):
    """Tesseract sometimes returns the letters of Arabic words back to front. Flip a word when it is clearly reversed."""
    out = []
    for t in tokens:
        if _is_arabic_word(t) and _word_score(t) <= -2.0:
            core = t.strip('.,:;!?()[]«»"\'،؛؟')
            t = t.replace(core, core[::-1]) if core else t
        out.append(t)
    return out


def _group_runs(pairs, rtl_base):
    """Visual (left→right) (token, box) pairs → logical order, keeping Latin/number runs readable inside Arabic text."""
    def is_rtl(t):
        return any('\u0590' <= c <= '\u08FF' or '\uFB1D' <= c <= '\uFEFF' for c in t)
    runs, run, run_rtl = [], [], None
    for pair in pairs:
        t = pair[0]
        r = is_rtl(t) or (run_rtl is not None and not any(c.isalpha() for c in t) and run_rtl)
        if run_rtl is None or r == run_rtl:
            run.append(pair); run_rtl = r
        else:
            runs.append((run, run_rtl)); run, run_rtl = [pair], r
    if run:
        runs.append((run, run_rtl))
    if rtl_base:
        runs.reverse()
    result = []
    for run, r in runs:
        result.extend(reversed(run) if r else run)
    return result


def _lines_from_words(words):
    """Words with boxes → text lines in logical order: [(block, text, y0, y1, [(x0, y0, x1, y1, word), …])]."""
    from collections import OrderedDict
    lines = OrderedDict()
    for x0, y0, x1, y1, text, block, line, _ in words:
        if text.strip():
            lines.setdefault((block, line), []).append((x0, y0, x1, y1, text))
    page_votes = sum(_word_score(it[4]) for items in lines.values() for it in items)
    prepared = []
    for (block, _), items in lines.items():
        items.sort(key=lambda it: (it[0] + it[2]) / 2)
        tokens = [it[4] for it in items]
        ar = sum(1 for t in tokens if _is_arabic_word(t))
        lat = sum(1 for t in tokens if any(c.isascii() and c.isalpha() for c in t))
        rtl_base = ar >= lat and ar > 0
        tokens = _fix_reversed_line(tokens, page_votes)
        pairs = _group_runs(list(zip(tokens, items)), rtl_base)
        boxes = [(it[0], it[1], it[2], it[3], tok) for tok, it in pairs]
        prepared.append((block, ' '.join(tok for tok, _ in pairs), min(it[1] for it in items),
                         max(it[3] for it in items), boxes))
    return prepared


def _clean_ocr_text(text):
    import re
    import unicodedata
    text = re.sub('[\u200e\u200f\u202a-\u202e\u2066-\u2069]', '', text)
    text = unicodedata.normalize('NFKC', text) if re.search('[\uFB50-\uFDFF\uFE70-\uFEFF]', text) else text
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(' ([.,:;!?،؛؟])', r'\1', text) if False else text
    return text


def _score_text(text):
    """Rough quality of an OCR result: share of real letters/digits, few lonely symbols."""
    import re
    chars = [c for c in text if not c.isspace()]
    if not chars:
        return 0.0
    good = sum(1 for c in chars if c.isalnum())
    tokens = text.split()
    lonely = sum(1 for t in tokens if len(t) == 1 and not t.isalnum())
    return good / len(chars) * 100 + len(chars) * 0.01 - lonely * 2


def _recognize_words(gray, language, tessdata):
    import numpy as np
    import pymupdf
    h, w = gray.shape
    pix = pymupdf.Pixmap(pymupdf.csGRAY, w, h, np.ascontiguousarray(gray).tobytes(), False)
    with pymupdf.open() as doc:
        page = doc.new_page(width=w, height=h)
        page.insert_image(page.rect, pixmap=pix)
        textpage = page.get_textpage_ocr(language=language, dpi=72, full=True, tessdata=str(tessdata))
        return page.get_text('words', textpage=textpage)


def _join_lines(lines):
    out, last_block, last_y1 = [], None, None
    for block, text, y0, y1, *_ in lines:
        if last_block is not None and block != last_block:
            out.append('')
        elif last_y1 is not None and y0 - last_y1 > 1.3 * max(1.0, y1 - y0):
            out.append('')
        out.append(text)
        last_block, last_y1 = block, y1
    return _clean_ocr_text('\n'.join(out)).strip()


def _recognize_gray(gray, language, tessdata):
    """Run the OCR engine on a grey picture; returns (text, number of lines) in reading order."""
    lines = _lines_from_words(_recognize_words(gray, language, tessdata))
    return _join_lines(lines), len(lines)


def _line_bands(gray):
    """Rows of the page that hold one line of text each: [(top, bottom)], and whether the page has columns."""
    import cv2
    import numpy as np
    h, w = gray.shape
    blur = cv2.GaussianBlur(gray, (0, 0), max(1.0, min(h, w) / 600))
    _, ink = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2)))
    rows = cv2.GaussianBlur(ink.sum(axis=1).astype('float32').reshape(-1, 1), (1, 9), 0).ravel() / 255.0
    thr = max(3.0, 0.004 * w, 0.12 * float(np.percentile(rows, 97)))
    on = rows > thr
    bands, start = [], None
    for y, flag in enumerate(on):
        if flag and start is None:
            start = y
        elif not flag and start is not None:
            bands.append([start, y]); start = None
    if start is not None:
        bands.append([start, h])
    if not bands:
        return [], False
    heights = sorted(b[1] - b[0] for b in bands)
    typical = heights[len(heights) // 2]
    merged = [bands[0]]
    for t, b in bands[1:]:
        if t - merged[-1][1] < 0.3 * typical:
            merged[-1][1] = b
        else:
            merged.append([t, b])
    merged = [b for b in merged if b[1] - b[0] >= max(8, 0.35 * typical)]
    # columns: a clear empty vertical band in the middle of most lines
    columns = False
    if len(merged) >= 6:
        cols = ink.sum(axis=0).astype('float32')
        mid = cols[int(w * 0.3):int(w * 0.7)]
        gutter = (mid <= 0.0015 * ink.shape[0] * 255).astype(int)
        run = best = 0
        for v in gutter:
            run = run + 1 if v else 0
            best = max(best, run)
        columns = best > 0.035 * w
    return [(a, b) for a, b in merged], columns


def _strip_text(strip, scale, language, tessdata):
    import cv2
    if scale != 1.0:
        strip = cv2.resize(strip, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    strip = cv2.copyMakeBorder(strip, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
    try:
        lines = _lines_from_words(_recognize_words(strip, language, tessdata))
    except Exception:
        return ''
    return ' '.join(t for _, t, *_ in lines).strip()


def _best_strip_text(strip, language, tessdata):
    """One line, read at several sizes: the OCR engine is moody about size, so take the reading most others agree with."""
    import difflib
    key = lambda t: ''.join(t.split())
    results = {sc: _strip_text(strip, sc, language, tessdata) for sc in (0.8, 1.3)}
    if key(results[0.8]) and key(results[0.8]) == key(results[1.3]):
        return results[0.8]
    for sc in (1.0, 0.65, 1.7, 1.15):
        results[sc] = _strip_text(strip, sc, language, tessdata)
        found = [t for t in results.values() if key(t)]
        # stop as soon as two readings agree exactly
        for t in found:
            if sum(1 for u in found if key(u) == key(t)) >= 2:
                return t
    found = [t for t in results.values() if key(t)]
    if not found:
        return ''
    def agreement(t):
        return sum(difflib.SequenceMatcher(None, key(t), key(u), autojunk=False).ratio() for u in found if u is not t)
    return max(found, key=lambda t: agreement(t) + 0.01 * _score_text(t) + 0.15 * sum(_word_score(w) for w in t.split()))


def _recognize_by_lines(gray, bands, language, tessdata):
    """Read each text line on its own: Tesseract's page layout sometimes skips lines, a single line it rarely does."""
    h, w = gray.shape
    out = []
    for top, bottom in bands:
        pad = int(max(6, 0.45 * (bottom - top)))
        text = _best_strip_text(gray[max(0, top - pad):min(h, bottom + pad), :], language, tessdata)
        if text:
            out.append((0, text, float(top), float(bottom)))
    return _join_lines(out), len(out)


def _page_rgb(page, dpi):
    import numpy as np
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    return np.frombuffer(pix.samples, dtype='uint8').reshape(pix.h, pix.w, 3).copy()


def _read_lines(prepared, language, tessdata):
    """Lines of a prepared page, in reading order, with the box of every word. Skipped lines are read one by one."""
    bands, columns = _line_bands(prepared)
    lines = _lines_from_words(_recognize_words(prepared, language, tessdata))
    if bands and not columns and len(bands) <= 70:
        def covered(top, bottom):
            return any(min(bottom, y1) - max(top, y0) >= 0.4 * (bottom - top) for _, _, y0, y1, *_ in lines)
        h, w = prepared.shape
        added = False
        for top, bottom in bands:
            if covered(top, bottom):
                continue
            pad = int(max(6, 0.45 * (bottom - top)))
            text = _best_strip_text(prepared[max(0, top - pad):min(h, bottom + pad), :], language, tessdata)
            if text:
                lines.append((9999, text, float(top), float(bottom), [(0.0, float(top), float(w), float(bottom), text)]))
                added = True
        if added:
            lines.sort(key=lambda it: it[2])
    return lines


def ocr_array(rgb, *, language='ara+eng', accurate=True):
    """Best text of a picture (numpy RGB). Tries a clean grey and a pure black-and-white version."""
    tessdata = find_tessdata()
    if tessdata is None:
        raise RuntimeError('OCR language data missing (ara.traineddata and eng.traineddata). '
                           'Use the complete Morphix package, which includes both languages.')
    try:
        import cv2  # noqa: F401
    except Exception:
        return _recognize_gray(rgb.mean(axis=2).astype('uint8') if rgb.ndim == 3 else rgb, language, tessdata)[0]
    best = _join_lines(_read_lines(prepare_image(rgb), language, tessdata))
    if accurate and (len(''.join(best.split())) < 400 or _score_text(best) < 92):
        # short or doubtful result: a second reading of a black-and-white version, keep the better one
        alt = _join_lines(_read_lines(prepare_image(rgb, binarize=True), language, tessdata))
        if _score_text(alt) > _score_text(best):
            best = alt
    return best


def ocr_layer_pdf(rgb, tessdata, language='ara+eng'):
    """One-page PDF with an invisible, selectable and searchable text layer for the picture (no picture inside).

    The text is read from an enhanced copy and written word by word in the right logical order, so Arabic
    search and copy work, including lines that the plain page reading would have skipped.
    """
    import pymupdf
    prepared = prepare_image(rgb, geometric=False, pad=False)
    lines = _read_lines(prepared, language, tessdata)
    ph, pw = prepared.shape
    H, W = rgb.shape[:2]
    sx, sy = W / pw, H / ph
    font_file = Path(__file__).resolve().parent / 'assets' / 'fonts' / 'IBMPlexSansArabic-Regular.ttf'
    doc = pymupdf.open()
    page = doc.new_page(width=W, height=H)
    font = pymupdf.Font(fontfile=str(font_file)) if font_file.is_file() else pymupdf.Font('helv')
    writer = pymupdf.TextWriter(page.rect)
    import re
    arabic = re.compile('[' + _AR_RE + ']')
    for _, _, _, _, boxes in lines:
        for x0, y0, x1, y1, word in boxes:
            height = max(4.0, (y1 - y0) * sy * 0.8)
            try:
                natural = font.text_length(word, fontsize=1.0) or 1.0
                size = max(0.5 * height, min(1.6 * height, (x1 - x0) * sx / natural))
                writer.append((x0 * sx, y1 * sy - (y1 - y0) * sy * 0.2), word, font=font, fontsize=size,
                              right_to_left=bool(arabic.search(word)))
            except Exception:
                continue
    writer.write_text(page, render_mode=3)
    data = doc.tobytes()
    doc.close()
    return data


def _ocr_page(page, *, language='ara+eng', dpi=220):
    if not 120 <= dpi <= 400:
        raise ValueError('OCR DPI must be between 120 and 400')
    return ocr_array(_page_rgb(page, dpi), language=language)


def extract_pdf_text(paths, out_dir, progress=None, *, force_ocr=False, dpi=220):
    """Export UTF-8 TXT with native text plus OCR for scanned pages.

    A partial scanned/native PDF is processed page-by-page, avoiding OCR on the
    pages that already have useful text. Optionally force OCR on all pages.
    No empty TXT is produced for unreadable inputs.
    """
    import pymupdf as fitz

    outputs = []
    output_folder = Path(out_dir)
    output_folder.mkdir(parents=True, exist_ok=True)
    from core_ops import unique_path

    for index, path in enumerate(paths, 1):
        pdf = Path(path)
        with fitz.open(pdf) as doc:
            if doc.needs_pass:
                raise ValueError(f'Password-protected PDF: {pdf.name}')
            if not doc.is_pdf:
                raise ValueError(f'Not a PDF: {pdf.name}')
            parts = []
            extracted = False
            for page_number, page in enumerate(doc, 1):
                text = page.get_text('text', sort=True).strip()
                if force_ocr or len(''.join(text.split())) < 8:
                    text = _ocr_page(page, dpi=dpi)
                if text:
                    extracted = True
                parts.append(f'===== Page {page_number} =====\n{text}')
            if not extracted:
                raise ValueError(f'No text recognized in {pdf.name}; the file may be blank or low resolution.')
            dest = unique_path(output_folder, f'{pdf.stem}_text.txt')
            dest.write_text('\n\n'.join(parts) + '\n', encoding='utf-8-sig')
            outputs.append(dest)
        if progress:
            progress(round(index * 100 / len(paths)))
    return outputs


def searchable_pdf(paths, out_dir, progress=None, *, dpi=200):
    """Build a searchable PDF; OCR image-only pages, preserve native PDF pages.

    Image-only pages are rasterized at a fixed DPI, then Tesseract embeds a
    transparent selectable text layer. Native text/vector pages are copied
    losslessly. This is not the same as editing OCR text in the original layout.
    """
    import pymupdf as fitz
    from core_ops import unique_path

    tessdata = find_tessdata()
    if tessdata is None:
        raise RuntimeError('OCR language data missing (ara.traineddata and eng.traineddata).')
    if not 120 <= dpi <= 400:
        raise ValueError('OCR DPI must be between 120 and 400')
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    outputs = []
    for i, path in enumerate(paths, 1):
        source = Path(path)
        with fitz.open(source) as original, fitz.open() as result:
            if original.needs_pass:
                raise ValueError(f'Password-protected PDF: {source.name}')
            if not original.is_pdf:
                raise ValueError(f'Not a PDF: {source.name}')
            for page_no, page in enumerate(original):
                native_text = page.get_text('text', sort=True).strip()
                if len(''.join(native_text.split())) >= 8:
                    result.insert_pdf(original, from_page=page_no, to_page=page_no)
                else:
                    # keep the scanned page exactly as it is and lay an invisible text layer over it
                    result.insert_pdf(original, from_page=page_no, to_page=page_no)
                    target = result[-1]
                    with fitz.open('pdf', ocr_layer_pdf(_page_rgb(page, dpi), tessdata)) as layer:
                        target.show_pdf_page(target.rect, layer, 0, overlay=True)
            destination = unique_path(folder, f'{source.stem}_searchable.pdf')
            result.save(destination, deflate=True, garbage=3)
            outputs.append(destination)
        if progress:
            progress(round(i * 100 / len(paths)))
    return outputs


def extract_image_text(paths, out_dir, progress=None, *, dpi=220):
    """OCR images into UTF-8 text, for Arabic and English; no cloud upload.

    Ordinary mathematical symbols may be recognized, but equation layout and
    LaTeX reconstruction require a specialized math OCR model.
    """
    import pymupdf
    from PIL import Image, ImageOps
    from core_ops import unique_path
    from io import BytesIO

    output_folder = Path(out_dir)
    output_folder.mkdir(parents=True, exist_ok=True)
    outputs = []
    for index, source in enumerate(paths, 1):
        source = Path(source)
        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original).convert('RGB')
            # Normalize unsupported formats (HEIC/WebP etc.) to PNG in memory.
            data = BytesIO()
            image.save(data, format='PNG')
            image_data = data.getvalue()
        import numpy as np
        text = ocr_array(np.asarray(image))
        if not text.strip():
            raise ValueError(f'No recognizable text in {source.name}')
        dest = unique_path(output_folder, source.stem + '_text.txt')
        dest.write_text(text + '\n', encoding='utf-8-sig')
        outputs.append(dest)
        if progress:
            progress(round(index * 100 / len(paths)))
    return outputs
