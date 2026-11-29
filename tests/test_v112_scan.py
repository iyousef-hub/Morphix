"""Morphix 1.12: scanner — edge finding on pale tables, new looks, fine tuning, straighten, trim, text output."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import cv2
import pymupdf
import scan_engine as se
import test_v112_ocr as helper

PAGE_W, PAGE_H = 800, 1130


def _page():
    text = helper._render(helper.AR + helper.EN, True, dpi=170)
    page = np.full((PAGE_H, PAGE_W, 3), 250, np.uint8)
    t = cv2.resize(text, (PAGE_W - 120, int(text.shape[0] * (PAGE_W - 120) / text.shape[1])))
    page[60:60 + t.shape[0], 60:60 + t.shape[1]] = t
    return page


def _photo(path, table, quad, shadow=0.0, seed=1):
    rng = np.random.default_rng(seed)
    size = (1500, 1150)
    page = _page()
    base = np.full((size[1], size[0], 3), table, np.float32) + rng.normal(0, 3, (size[1], size[0], 3))
    src = np.float32([[0, 0], [PAGE_W, 0], [PAGE_W, PAGE_H], [0, PAGE_H]])
    m = cv2.getPerspectiveTransform(src, np.float32(quad))
    warped = cv2.warpPerspective(page, m, size, flags=cv2.INTER_CUBIC)
    mask = cv2.warpPerspective(np.full((PAGE_H, PAGE_W), 255, np.uint8), m, size)[:, :, None] / 255.0
    out = base * (1 - mask) + warped * mask
    if shadow:
        out *= np.tile(np.linspace(1 - shadow, 1.0, size[0]), (size[1], 1))[:, :, None]
    out = cv2.GaussianBlur(out + rng.normal(0, 4, out.shape), (0, 0), 1.0)
    cv2.imwrite(str(path), cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return [[x / size[0], y / size[1]] for x, y in quad]


QUAD = [[400, 130], [1100, 150], [1130, 1020], [370, 1000]]


@pytest.mark.parametrize('table,shadow', [((120, 80, 45), 0.0), ((226, 226, 226), 0.18), ((150, 150, 150), 0.3)])
def test_finds_the_sheet_on_dark_pale_and_shadowed_tables(tmp_path, table, shadow):
    truth = _photo(tmp_path / 'p.jpg', table, QUAD, shadow)
    corners, found = se.find_document(se.load_rgb(tmp_path / 'p.jpg', 1600))
    assert found
    assert np.abs(np.array(corners) - np.array(truth)).max() < 0.03


def test_every_look_and_adjustment_works(tmp_path):
    _photo(tmp_path / 'p.jpg', (120, 80, 45), QUAD)
    page = {'path': str(tmp_path / 'p.jpg'), 'corners': se.find_document(se.load_rgb(tmp_path / 'p.jpg'))[0]}
    seen = {}
    for look in se.FILTERS:
        img = se.process_page(page['path'], {**page, 'filter': look}, max_side=1200)
        assert img.dtype == np.uint8 and img.shape[0] > 300
        seen[look] = img
    assert seen['bw'].ndim == 2 and set(np.unique(seen['bw'])) <= {0, 255}
    base = se.process_page(page['path'], {**page, 'filter': 'enhanced'}, max_side=1200)
    bright = se.process_page(page['path'], {**page, 'filter': 'enhanced', 'adjust': {'brightness': -40}}, max_side=1200)
    assert bright.mean() < base.mean()
    sharp = se.process_page(page['path'], {**page, 'filter': 'gray', 'adjust': {'sharpen': 80}}, max_side=1200)
    assert sharp.std() >= seen['gray'].std() - 1


def test_straighten_and_trim():
    page = _page()
    h, w = page.shape[:2]
    tilted = cv2.warpAffine(page, cv2.getRotationMatrix2D((w / 2, h / 2), 3.0, 1), (w, h), borderValue=(250, 250, 250))
    from ocr_engine import _deskew_angle
    before = abs(_deskew_angle(cv2.cvtColor(tilted, cv2.COLOR_RGB2GRAY)))
    after = abs(_deskew_angle(cv2.cvtColor(se.straighten(tilted), cv2.COLOR_RGB2GRAY)))
    assert before > 1.5 and after < 0.8
    trimmed = se.trim_margins(page)
    assert trimmed.shape[0] < page.shape[0]


def test_build_scan_outputs(tmp_path):
    _photo(tmp_path / 'a.jpg', (226, 226, 226), QUAD, 0.15)
    corners = se.find_document(se.load_rgb(tmp_path / 'a.jpg'))[0]
    pages = [{'path': str(tmp_path / 'a.jpg'), 'corners': corners, 'rotation': 0, 'filter': 'enhanced'}]
    pdf = se.build_scan(pages, tmp_path, name='Doc', page_size='a5', margin='normal', straighten=True, trim=True)[0]
    with pymupdf.open(pdf) as d:
        assert len(d) == 1 and abs(min(d[0].rect.width, d[0].rect.height) - 419.53) < 1
    txt = se.build_scan(pages, tmp_path, name='Doc', output='text')[0]
    text = txt.read_text(encoding='utf-8-sig')
    assert 'الطائف' in text and 'Computer' in text
    searchable = se.build_scan(pages, tmp_path, name='Doc2', ocr=True)[0]
    with pymupdf.open(searchable) as d:
        assert d[0].search_for('الطائف')
    images = se.build_scan(pages, tmp_path, name='Img', output='images', quality='small')
    assert images and images[0].suffix in ('.jpg', '.png')


def test_dialog_has_new_tools(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    _photo(tmp_path / 'a.jpg', (120, 80, 45), QUAD)
    from scan_dialog import ScanDialog
    dlg = ScanDialog([str(tmp_path / 'a.jpg')])
    assert {'brightness', 'contrast', 'sharpen', 'fine'} <= set(dlg.sliders)
    dlg.sliders['brightness'][0].setValue(15)
    dlg.sliders['fine'][0].setValue(-6)
    opts = dlg.options()
    assert opts['scan_pages'][0]['adjust']['brightness'] == 15 and opts['scan_pages'][0]['fine'] == -3.0
    assert {'scan_straighten', 'scan_trim', 'scan_margin'} <= set(opts)
    assert dlg.output.findData('text') >= 0 and dlg.size.findData('a5') >= 0
