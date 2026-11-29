"""Morphix 1.12: more accurate OCR (Arabic word order, mixed Arabic/English lines, photos, searchable PDF)."""
import difflib
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pymupdf
import ocr_engine as oe

pytestmark = pytest.mark.skipif(oe.find_tessdata() is None, reason='OCR language data not available')

AR = ['بسم الله الرحمن الرحيم', 'مرحبا بكم في جامعة الطائف، كلية علوم وهندسة الحاسب',
      'يتم تخزين البيانات في الذاكرة ثم معالجتها بواسطة المعالج.']
MIX = ['نظام التشغيل Linux يدعم بروتوكول TCP/IP بشكل كامل.', 'تم إصدار الإصدار 2026 من برنامج Morphix في نوفمبر.']
EN = ['Computer Architecture and Organization', 'The processor fetches, decodes and executes instructions.']


def _render(lines, rtl, dpi=150):
    html = ''.join(f"<p style='margin:0 0 14px 0'>{l}</p>" for l in lines)
    story = pymupdf.Story(html=f"<div dir='{'rtl' if rtl else 'ltr'}' style=\"font-family:'DejaVu Sans';font-size:15pt\">{html}</div>")
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), 't.pdf')
    writer = pymupdf.DocumentWriter(path)
    box = pymupdf.Rect(0, 0, 520, 60 + len(lines) * 45)
    dev = writer.begin_page(box)
    story.place(box + (30, 20, -30, -20))
    story.draw(dev)
    writer.end_page()
    writer.close()
    pix = pymupdf.open(path)[0].get_pixmap(dpi=dpi, alpha=False)
    return np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3).copy()


def _noisy(rgb, seed=3):
    import cv2
    h, w = rgb.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), 2.5, 1)
    img = cv2.warpAffine(rgb, m, (w, h), borderValue=(235, 235, 235))
    img = cv2.GaussianBlur(img, (0, 0), 1.0).astype(np.float32)
    img *= np.tile(np.linspace(0.6, 1.05, w), (h, 1))[:, :, None]     # shadow on one side
    img = img * 0.85 + 25 + np.random.default_rng(seed).normal(0, 9, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def _similar(a, b):
    n = lambda s: re.sub(r'\s+', ' ', s).strip()
    return difflib.SequenceMatcher(None, n(a), n(b), autojunk=False).ratio()


def test_arabic_keeps_reading_order():
    text = oe.ocr_array(_render(AR, True))
    assert text.splitlines()[0].strip() == 'بسم الله الرحمن الرحيم'
    assert _similar(text, '\n'.join(AR)) > 0.95


def test_mixed_arabic_english_lines_every_line_is_read():
    text = oe.ocr_array(_render(MIX, True))
    assert 'Linux' in text and 'Morphix' in text and 'TCP/IP' in text and '2026' in text
    assert _similar(text, '\n'.join(MIX)) > 0.93


def test_english_clean_and_photo_like():
    clean = _render(EN, False)
    assert _similar(oe.ocr_array(clean), '\n'.join(EN)) > 0.98
    assert _similar(oe.ocr_array(_noisy(clean)), '\n'.join(EN)) > 0.93


def test_tilted_shadowed_arabic_photo():
    text = oe.ocr_array(_noisy(_render(AR, True)))
    assert _similar(text, '\n'.join(AR)) > 0.9


def test_searchable_pdf_finds_arabic_words(tmp_path):
    import cv2
    png = tmp_path / 'page.png'
    cv2.imwrite(str(png), cv2.cvtColor(_render(AR, True), cv2.COLOR_RGB2BGR))
    doc = pymupdf.open()
    page = doc.new_page(width=520, height=200)
    page.insert_image(page.rect, filename=str(png))
    src = tmp_path / 'scan.pdf'
    doc.save(str(src))
    out = oe.searchable_pdf([src], tmp_path)[0]
    with pymupdf.open(out) as result:
        assert result[0].search_for('الطائف') and result[0].search_for('المعالج')
