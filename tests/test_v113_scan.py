"""Morphix 1.13: scanner — live camera logic, mirror, crop, pen / highlighter / eraser, look previews, many photos → one PDF."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import cv2
import pymupdf
from PIL import Image

import scan_engine as se

SHEET = [[0.2, 0.12], [0.78, 0.15], [0.82, 0.85], [0.17, 0.82]]


def _photo(path, label='Hello'):
    img = np.full((900, 1200, 3), (120, 110, 100), np.uint8)
    q = np.array([[int(x * 1200), int(y * 900)] for x, y in SHEET])
    cv2.fillPoly(img, [q], (245, 245, 240))
    for i in range(10):
        cv2.putText(img, f'{label} line {i}', (300, 220 + i * 45), cv2.FONT_HERSHEY_SIMPLEX, .9, (30, 30, 30), 2)
    Image.fromarray(img).save(path, quality=92)
    return str(path)


def test_flip_and_crop():
    a = np.arange(60, dtype=np.uint8).reshape(6, 10)
    assert (se.flip(a, horizontal=True) == a[:, ::-1]).all()
    assert (se.flip(a, vertical=True) == a[::-1]).all()
    big = np.zeros((200, 100, 3), np.uint8)
    assert se.crop_rect(big, (0.0, 0.0, 0.5, 0.5)).shape[:2] == (100, 50)
    assert se.crop_rect(big, (0.5, 0.5, 0.0, 0.0)).shape[:2] == (100, 50)      # corners in any order
    assert se.crop_rect(big, (0.1, 0.1, 0.1005, 0.9)).shape == big.shape         # a sliver is ignored
    assert se.crop_rect(big, None).shape == big.shape


def test_marks_on_colour_and_black_white():
    page = np.full((400, 300, 3), 255, np.uint8)
    out = se.draw_marks(page, [{'t': 'pen', 'c': 'red', 'w': 0.02, 'p': [(0.1, 0.1), (0.9, 0.9)]}])
    assert out.shape == page.shape and (out != 255).any() and (page == 255).all()      # drawn on a copy
    r, g, b = out[200, 150]
    assert r > 150 and g < 90 and b < 90
    # highlighter multiplies: dark text stays dark, white turns yellow
    text = page.copy(); text[190:210, 100:200] = 0
    hi = se.draw_marks(text, [{'t': 'hi', 'c': 'yellow', 'w': 0.2, 'p': [(0.2, 0.5), (0.8, 0.5)]}])
    assert hi[200, 150].sum() == 0 and hi[175, 150][2] < 100 and hi[175, 150][0] > 200
    # eraser whitens, even on a black & white page (stays 2-D)
    bw = np.zeros((100, 100), np.uint8)
    erased = se.draw_marks(bw, [{'t': 'erase', 'w': 0.2, 'p': [(0.5, 0.5)]}])
    assert erased.ndim == 2 and erased[50, 50] == 255 and erased[0, 0] == 0
    # a pen on a black & white page turns it into colour so the colour survives
    assert se.draw_marks(bw, [{'t': 'pen', 'c': 'blue', 'w': 0.05, 'p': [(0.5, 0.5)]}]).ndim == 3
    assert se.draw_marks(page, []) is page


def test_render_page_uses_flip_crop_marks(tmp_path):
    src = _photo(tmp_path / 'a.jpg')
    rgb = se.load_rgb(src)
    base = {'corners': [list(c) for c in SHEET], 'filter': 'original'}
    full = se.render_page(rgb, base)
    cropped = se.render_page(rgb, {**base, 'crop': (0, 0, 0.5, 0.5)})
    assert abs(cropped.shape[0] - full.shape[0] // 2) <= 2 and abs(cropped.shape[1] - full.shape[1] // 2) <= 2
    flipped = se.render_page(rgb, {**base, 'flip_h': True})
    assert flipped.shape == full.shape and np.abs(flipped.astype(int) - full.astype(int)).mean() > 5
    marked = se.render_page(rgb, {**base, 'marks': [{'t': 'pen', 'c': 'red', 'w': 0.02, 'p': [(0.1, 0.1), (0.9, 0.9)]}]})
    assert (marked != full).any()


def test_look_previews_cover_every_look(tmp_path):
    rgb = se.load_rgb(_photo(tmp_path / 'a.jpg'))
    previews = se.look_previews(rgb, {'corners': SHEET})
    assert set(previews) == set(se.FILTERS)
    assert all(max(v.shape[:2]) <= 240 for v in previews.values())


def test_sharpness_tells_blur():
    rng = np.random.default_rng(3)
    sharp = (rng.random((480, 640, 3)) * 255).astype(np.uint8)
    blur = cv2.GaussianBlur(sharp, (0, 0), 8)
    assert se.sharpness(sharp) > 10 * se.sharpness(blur)


def test_auto_capture_waits_then_fires_once_then_waits_for_a_new_page():
    from scan_camera import AutoCapture
    ac = AutoCapture(hold=1.0)
    quad = [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    t = 0.0
    fired = []
    for _ in range(40):                                   # sheet still, sharp, 0.2 s apart
        if ac.update(quad, True, 120.0, t):
            fired.append(round(t, 1))
        t += 0.2
    assert len(fired) == 1 and 1.0 <= fired[0] <= 1.6, fired      # once, after about a second
    # the same page still there: no second shot
    assert not any(ac.update(quad, True, 120.0, t + i * 0.2) for i in range(30))
    # the sheet leaves, a new one arrives at a different place: shoots again
    t += 10
    for i in range(6):
        ac.update(None or quad, False, 0.0, t + i * 0.2)
    new = [[0.1, 0.1], [0.6, 0.12], [0.62, 0.7], [0.12, 0.72]]
    fired = [ac.update(new, True, 120.0, t + 2 + i * 0.2) for i in range(12)]
    assert sum(fired) == 1


def test_auto_capture_ignores_a_moving_or_blurry_sheet():
    from scan_camera import AutoCapture
    ac = AutoCapture(hold=1.0)
    t = 0.0
    for i in range(30):                                   # sheet keeps moving
        d = 0.05 * (i % 2)
        q = [[0.2 + d, 0.2], [0.8 + d, 0.2], [0.8 + d, 0.8], [0.2 + d, 0.8]]
        assert not ac.update(q, True, 120.0, t)
        t += 0.2
    ac = AutoCapture(hold=1.0)
    q = [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
    assert not any(ac.update(q, True, 5.0, i * 0.2) for i in range(40))     # never sharp


def test_camera_dialog_with_a_fake_camera(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import scan_camera
    photo = cv2.cvtColor(np.asarray(Image.open(_photo(tmp_path / 'f.jpg')).convert('RGB')), cv2.COLOR_RGB2BGR)

    class Fake:
        def isOpened(self): return True
        def read(self): return True, photo.copy()
        def release(self): pass
        def set(self, *a): return True

    monkeypatch.setattr(scan_camera, 'open_camera', lambda *a, **k: Fake())
    d = scan_camera.CameraDialog(single=False)
    d._open()
    for _ in range(6):
        d._tick()
    assert d._frame is not None and d._found and d._corners
    d.capture()
    d.capture()
    shots = d.done_shots()
    assert len(shots) == 2 and all(Path(p).is_file() and Image.open(p).size == (1200, 900) for p, _ in shots)
    assert shots[0][1] and len(shots[0][1]) == 4                # the corners travel with the picture
    d._undo()
    assert len(d.done_shots()) == 1
    d.accept()
    assert d.cap is None


def test_scan_dialog_flow_many_photos_one_pdf(tmp_path):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from scan_dialog import ScanDialog
    shots = [_photo(tmp_path / f'p{i}.jpg', f'Page{i}') for i in range(3)]
    d = ScanDialog(shots)
    for _ in range(40):
        app.processEvents()
    assert len(d.pages) == 3
    d.list.setCurrentRow(1)
    d._flip('flip_h')
    d._mode(2)
    d._stroke({'t': 'pen', 'c': 'red', 'w': 0.01, 'p': [(0.2, 0.2), (0.6, 0.6)]})
    assert d.pages[1]['marks'] and d.options()['scan_pages'][1]['marks']
    d._crop_done((0.0, 0.0, 0.5, 1.0))                              # cropping drops strokes (shape changed)
    assert d.options()['scan_pages'][1]['marks'] == []
    assert d.options()['scan_pages'][1]['crop'] == [0.0, 0.0, 0.5, 1.0]
    d._duplicate()
    assert len(d.pages) == 4
    d._refresh_looks()
    assert not d.look_buttons['bw'].icon().isNull()
    d.output.setCurrentIndex(0)
    assert '4' in d.save.text()
    opts = d.options()
    out = se.build_scan(opts['scan_pages'], tmp_path / 'out', name='Many', ocr=False, quality='small')
    assert len(out) == 1 and out[0].suffix == '.pdf'
    with pymupdf.open(out[0]) as pdf:
        assert pdf.page_count == 4


def test_drop_images_on_the_window(tmp_path):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from scan_dialog import ScanDialog
    d = ScanDialog([])
    assert d.acceptDrops()
    d.add_paths([_photo(tmp_path / 'x.jpg'), str(tmp_path / 'missing.jpg'), str(tmp_path / 'note.txt')])
    assert len(d.pages) == 1
