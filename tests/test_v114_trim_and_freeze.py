"""1.14: video trim modes, and nothing slow runs on the interface thread."""
import os
import subprocess
import sys
import time

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import imageio_ffmpeg  # noqa: E402

import tools_engine as te  # noqa: E402


@pytest.fixture(scope='module')
def clip(tmp_path_factory):
    d = tmp_path_factory.mktemp('clip')
    out = d / 'c.mp4'
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-v', 'error', '-f', 'lavfi', '-i',
                    'testsrc=size=320x180:rate=25:duration=12', '-f', 'lavfi', '-i', 'sine=d=12',
                    '-c:v', 'libx264', '-g', '25', '-c:a', 'aac', '-shortest', str(out)], check=True)
    return out


def dur(p):
    return te.media_info(p)['duration']


def test_keep_remove_split(clip, tmp_path):
    keep = te.trim_media([clip], tmp_path, start='2', end='5')[0]
    assert abs(dur(keep) - 3) < 0.2
    cut = te.trim_media([clip], tmp_path, start='4', end='7', mode='remove')[0]
    assert abs(dur(cut) - 9) < 0.3 and te.media_info(cut)['audio']
    head = te.trim_media([clip], tmp_path, start='0', end='3', mode='remove')[0]
    assert abs(dur(head) - 9) < 0.2
    tail = te.trim_media([clip], tmp_path, start='9', end='12', mode='remove')[0]
    assert abs(dur(tail) - 9) < 0.2
    parts = te.trim_media([clip], tmp_path, mode='split', every=5)
    assert len(parts) == 3 and abs(sum(dur(p) for p in parts) - 12) < 0.5
    with pytest.raises(ValueError):
        te.trim_media([clip], tmp_path, start='0', end='12', mode='remove')
    with pytest.raises(ValueError):
        te.trim_media([clip], tmp_path, mode='split', every=0)


def test_audio_only_modes(tmp_path):
    mp3 = tmp_path / 'a.mp3'
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-v', 'error', '-f', 'lavfi', '-i', 'sine=d=10',
                    str(mp3)], check=True)
    assert abs(dur(te.trim_media([mp3], tmp_path, start='1', end='4')[0]) - 3) < 0.2
    assert abs(dur(te.trim_media([mp3], tmp_path, start='3', end='6', mode='remove')[0]) - 7) < 0.3
    assert len(te.trim_media([mp3], tmp_path, mode='split', every=4)) == 3


def test_trim_dialog_does_not_block(clip):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import action_dialogs as ad
    t0 = time.time()
    dlg = ad.TrimDialog(str(clip))
    assert time.time() - t0 < 0.5            # opens at once; the file is read in the background
    deadline = time.time() + 20
    while not dlg.loaded and time.time() < deadline:
        app.processEvents(); time.sleep(0.02)
    assert dlg.loaded and abs(dlg.duration - 12) < 0.3
    dlg.start_slider.setValue(2000); dlg.end_slider.setValue(6000)
    dlg.mode_remove.setChecked(True)
    o = dlg.options()
    assert o['trim_mode'] == 'remove' and o['trim_exact'] is True and o['trim_start'].startswith('00:00:02')
    dlg.mode_split.setChecked(True); dlg.every_edit.setText('00:05')
    assert dlg.options()['trim_every'] == 5
    dlg.mode_keep.setChecked(True)
    assert dlg.options()['trim_mode'] == 'keep'
    dlg.close(); dlg.deleteLater()


def test_addons_do_not_import_speech_engine():
    """Opening the Add-ons page must not import faster_whisper (slow, froze Windows)."""
    code = ("import sys, addons\n"
            "items = addons.catalogue()\n"
            "[ (i['installed'](), i.get('available', lambda: True)()) for i in items ]\n"
            "print('faster_whisper' in sys.modules)")
    out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'}).stdout.strip().splitlines()
    assert out and out[-1] == 'False'


def test_hang_watch_reports_a_frozen_window(tmp_path):
    code = ("import sys, time\n"
            "from PySide6.QtWidgets import QApplication\n"
            "app = QApplication([])\n"
            "import hang_watch\n"
            "hang_watch.start(app, limit=1.0)\n"
            "app.processEvents(); time.sleep(3.5)\n"      # block the interface thread
            "print('done')")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=root,
                       env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'})
    assert 'has not answered' in r.stderr and 'most recent call first' in r.stderr
