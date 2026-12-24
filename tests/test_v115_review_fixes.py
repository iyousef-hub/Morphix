"""v1.15.0 — the five problems found in the full tool review stay fixed."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pymupdf as fitz
from PIL import Image

import engine_core


class Progress:
    def __init__(self):
        self.messages = []

    def emit(self, value):
        pass

    def status(self, text):
        self.messages.append(text)


def test_square_qr_svg_has_full_finder_eyes_and_scans(tmp_path):
    import qr_maker
    text = 'https://example.com/morphix?x=1'
    svg = tmp_path / 'q.svg'
    qr_maker.save(text, str(svg), 'svg', style='square')
    assert 'width="3.02"' in svg.read_text(), 'the 3×3 centre of each finder eye must be drawn'
    try:
        from PySide6.QtGui import QGuiApplication, QImage, QPainter
        from PySide6.QtSvg import QSvgRenderer
    except Exception:
        pytest.skip('Qt SVG not available')
    QGuiApplication.instance() or QGuiApplication([])
    renderer = QSvgRenderer(str(svg))
    image = QImage(800, 800, QImage.Format_RGB32)
    image.fill(0xFFFFFFFF)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    png = tmp_path / 'q.png'
    image.save(str(png))
    assert qr_maker.decode(Image.open(png).convert('RGB')) == [text]


def test_compress_never_returns_a_bigger_file(tmp_path):
    import media_compress
    ffmpeg = engine_core.ensure_tool('ffmpeg') if hasattr(engine_core, 'ensure_tool') else None
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    src = tmp_path / 'already_small.mp4'
    subprocess.run([ffmpeg, '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc=duration=12:size=1280x720:rate=30',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '30', '-pix_fmt', 'yuv420p', str(src)], check=True)
    for mode in ('recommended', 'strength'):
        out_dir = tmp_path / mode
        outputs = media_compress.compress([str(src)], str(out_dir), None, mode=mode, strength=80)
        assert Path(outputs[0]).stat().st_size <= src.stat().st_size


def test_one_bad_file_does_not_stop_the_batch(tmp_path):
    good = tmp_path / 'good.png'
    Image.new('RGB', (40, 30), 'red').save(good)
    bad = tmp_path / 'bad.jpg'
    bad.write_bytes(b'this is not a picture')
    out = tmp_path / 'out'
    out.mkdir()
    progress = Progress()
    result = engine_core.execute('image_jpg', [str(bad), str(good)], str(out), progress, {})
    assert len(result) == 1 and Path(result[0]).exists()
    assert any(m.startswith('Skipped 1 of 2 files') and 'bad.jpg' in m for m in progress.messages)


def test_all_bad_files_give_a_plain_message(tmp_path):
    bad = tmp_path / 'bad.jpg'
    bad.write_bytes(b'nope')
    bad2 = tmp_path / 'bad2.png'
    bad2.write_bytes(b'nope')
    out = tmp_path / 'out'
    out.mkdir()
    with pytest.raises(RuntimeError) as info:
        engine_core.execute('image_png', [str(bad), str(bad2)], str(out), Progress(), {})
    assert 'bad.jpg' in str(info.value) and 'Traceback' not in str(info.value)
    assert 'UnidentifiedImageError' not in str(info.value)


def test_broken_pdf_message_is_plain(tmp_path):
    bad = tmp_path / 'broken.pdf'
    bad.write_bytes(b'%PDF-1.4\nnot really')
    out = tmp_path / 'out'
    out.mkdir()
    with pytest.raises(RuntimeError) as info:
        engine_core.execute('optimize_pdf', [str(bad)], str(out), Progress(), {})
    assert 'damaged' in str(info.value) and 'broken.pdf' in str(info.value)


def test_rar_is_listed_only_when_a_licensed_writer_exists(tmp_path, monkeypatch):
    import core_ops
    import main
    pdf = tmp_path / 'a.pdf'
    doc = fitz.open()
    doc.new_page()
    doc.save(pdf)
    monkeypatch.setattr(core_ops, 'rar_writer_available', lambda: False)
    assert 'rar_files' not in main.visible_actions([str(pdf)])
    assert 'zip_files' in main.visible_actions([str(pdf)])
    monkeypatch.setattr(core_ops, 'rar_writer_available', lambda: True)
    assert 'rar_files' in main.visible_actions([str(pdf)])


@pytest.mark.parametrize('rotation', [0, 90, 270])
def test_crop_pdf_really_removes_what_is_cut_off(tmp_path, rotation):
    src = tmp_path / 'p.pdf'
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((60, 120), 'KEEP-THIS-TEXT', fontsize=14)
    page.insert_text((300, 835), 'SECRET-BOTTOM-EDGE', fontsize=12)
    page.insert_text((4, 400), 'SECRET-LEFT-EDGE', fontsize=12)
    if rotation:
        page.set_rotation(rotation)
    doc.save(src)
    out = tmp_path / 'out'
    out.mkdir()
    result = engine_core.execute('crop_pdf', [str(src)], str(out), Progress(), {'margin_percent': 10})
    cropped = fitz.open(result[0])[0]
    assert cropped.rect.width < 595 or cropped.rect.height < 842
    cropped.set_rotation(0)
    cropped.set_cropbox(cropped.mediabox)          # look at everything still stored in the file
    stored = cropped.get_text()
    assert 'KEEP-THIS-TEXT' in stored
    assert 'SECRET-BOTTOM-EDGE' not in stored and 'SECRET-LEFT-EDGE' not in stored
