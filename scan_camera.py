"""Live camera for the scanner (Morphix 1.13): see the sheet's edges while you aim, shoot one page after another.

* The camera is read with OpenCV on the main thread (no extra Qt modules, so the app stays small).
* Every few frames the sheet is looked for; its outline is drawn on the live picture.
* Auto-capture: when the sheet has stayed still and sharp for about a second, the page is taken, then the
  camera waits until the sheet is moved or replaced before taking the next one.
* Every shot is saved as a full-size JPEG together with the corners that were found, so the scanner opens the
  page already straightened.
"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from i18n import tr

STYLE = """
QDialog { background:#08131F; color:#EAF4FF; }
QLabel { color:#DCEBFC; background:transparent; }
QLabel#hint { color:#93B2D3; font-size:12px; }
QPushButton { color:#EAF4FF; background:#1A3555; border:1px solid #31597F; border-radius:9px; padding:8px 14px; font-weight:600; }
QPushButton:hover { background:#24496F; }
QPushButton:disabled { color:#6F89AA; }
QPushButton#shutter { background:#FFFFFF; color:#0B1A2E; border:5px solid #55A3FB; border-radius:34px; min-width:68px; max-width:68px; min-height:68px; max-height:68px; padding:0; font-size:12px; }
QPushButton#shutter:hover { background:#E6F1FF; }
QPushButton#primary { background:#247FE4; border-color:#55A3FB; color:white; padding:9px 20px; }
QCheckBox { color:#DCEBFC; spacing:8px; }
"""


class AutoCapture:
    """Decides when to take the picture on its own. Fed once per look at the sheet; no Qt, easy to test.

    Fires when a sheet was found, its corners hardly moved for `hold` seconds, and the picture is sharp.
    After a shot it stays quiet until the sheet has moved (or gone) — so one page is never taken twice.
    """

    def __init__(self, hold=1.0, still=0.012, min_sharp=45.0, moved=0.07):
        self.hold, self.still, self.min_sharp, self.moved = hold, still, min_sharp, moved
        self.reset()

    def reset(self):
        self.anchor = None          # corners when the sheet last became still
        self.since = None
        self.shot = None            # corners of the page just taken
        self.gone = 0

    def progress(self, now):
        """0…1: how close the next automatic shot is (for the ring on screen)."""
        if self.anchor is None or self.since is None:
            return 0.0
        return max(0.0, min(1.0, (now - self.since) / self.hold))

    def update(self, corners, found, sharp, now):
        import scan_engine
        if not found:
            self.anchor, self.since = None, None
            self.gone += 1
            if self.gone >= 4:
                self.shot = None
            return False
        self.gone = 0
        if self.shot is not None:
            if scan_engine.corner_shift(corners, self.shot) < self.moved:
                self.anchor, self.since = None, None
                return False
            self.shot = None
        if self.anchor is None or scan_engine.corner_shift(corners, self.anchor) > self.still:
            self.anchor, self.since = corners, now
            return False
        if sharp < self.min_sharp:
            self.since = max(self.since, now - self.hold * 0.5)    # wait for focus, do not run the clock out
            return False
        if now - self.since >= self.hold:
            self.shot = corners
            self.anchor, self.since = None, None
            return True
        return False

    def took(self, corners):
        """A manual shot also counts as the page just taken."""
        self.shot = corners
        self.anchor, self.since = None, None


def _backends():
    import cv2
    if sys.platform == 'darwin':
        return [getattr(cv2, 'CAP_AVFOUNDATION', 0), 0]
    if sys.platform.startswith('win'):
        return [getattr(cv2, 'CAP_DSHOW', 0), getattr(cv2, 'CAP_MSMF', 0), 0]
    return [getattr(cv2, 'CAP_V4L2', 0), 0]


def open_camera(index, width=1920, height=1080):
    """Open camera `index` asking for a large picture. Returns the OpenCV capture or None."""
    import cv2
    for backend in _backends():
        try:
            cap = cv2.VideoCapture(index, backend) if backend else cv2.VideoCapture(index)
        except Exception:
            continue
        if cap is not None and cap.isOpened():
            if sys.platform != 'darwin':
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            try:
                cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
            except Exception:
                pass
            return cap
        if cap is not None:
            cap.release()
    return None


def np_rgb_to_qimage(arr):
    h, w = arr.shape[:2]
    return QImage(arr.data, w, h, 3 * w, QImage.Format_RGB888).copy()


class LiveView(QWidget):
    """The camera picture with the sheet's outline, a focus hint and the auto-capture ring."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(640, 440)
        self.image = None
        self.corners = None
        self.found = False
        self.sharp = 0.0
        self.progress = 0.0
        self.message = ''
        self.flash = 0.0

    def set_frame(self, image, corners=None, found=False, sharp=0.0, progress=0.0):
        self.image, self.corners, self.found, self.sharp, self.progress = image, corners, found, sharp, progress
        self.update()

    def _frame(self):
        if self.image is None:
            return QRectF(self.rect())
        iw, ih = self.image.width(), self.image.height()
        s = min(self.width() / iw, self.height() / ih)
        w, h = iw * s, ih * s
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor('#050C14'))
        if self.image is None:
            p.setPen(QColor('#93B2D3'))
            p.setFont(QFont(self.font().family(), 13))
            p.drawText(self.rect().adjusted(30, 0, -30, 0), Qt.AlignCenter | Qt.TextWordWrap, self.message)
            return
        f = self._frame()
        p.drawImage(f, self.image)
        if self.corners:
            poly = QPolygonF([QPointF(f.x() + x * f.width(), f.y() + y * f.height()) for x, y in self.corners])
            good = self.found
            color = QColor('#34D17A') if good else QColor('#FFB547')
            fill = QColor(color); fill.setAlpha(46 if good else 0)
            p.setBrush(fill)
            p.setPen(QPen(color, 3))
            p.drawPolygon(poly)
            p.setBrush(color)
            p.setPen(Qt.NoPen)
            for pt in poly:
                p.drawEllipse(pt, 6, 6)
        # focus chip
        sharp_ok = self.sharp >= 45
        chip = tr('In focus') if sharp_ok else tr('Hold steady — not sharp yet')
        p.setFont(QFont(self.font().family(), 11, QFont.DemiBold))
        w = p.fontMetrics().horizontalAdvance(chip) + 44
        box = QRectF(f.x() + 12, f.y() + 12, w, 28)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 150))
        p.drawRoundedRect(box, 14, 14)
        p.setBrush(QColor('#34D17A') if sharp_ok else QColor('#FFB547'))
        p.drawEllipse(QPointF(box.x() + 14, box.center().y()), 4.5, 4.5)
        p.setPen(QColor('#FFFFFF'))
        p.drawText(box.adjusted(26, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, chip)
        if self.progress > 0:
            r = QRectF(f.right() - 50, f.y() + 12, 36, 36)
            p.setPen(QPen(QColor(255, 255, 255, 70), 4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(r)
            p.setPen(QPen(QColor('#34D17A'), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(r, 90 * 16, int(-360 * 16 * self.progress))
        if self.flash > 0:
            p.fillRect(f, QColor(255, 255, 255, int(220 * self.flash)))


class CameraDialog(QDialog):
    """Shoot pages with the computer's camera. `shots` holds (path, corners) for every page taken."""

    def __init__(self, parent=None, single=False):
        super().__init__(parent)
        self.settings = QSettings('Morphix', 'Morphix')
        self.single = single                     # retake: close after the first page
        self.setWindowTitle(tr('Morphix · Camera'))
        self.setStyleSheet(STYLE)
        self.resize(1020, 760)
        self.shots = []
        self.cap = None
        self.index = int(self.settings.value('scan/camera', 0) or 0)
        self.dir = Path(tempfile.mkdtemp(prefix='morphix-scan-'))
        self._frame = None
        self._corners, self._found, self._sharp = None, False, 0.0
        self._tick_n = 0
        self.auto = AutoCapture()

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)
        head = QHBoxLayout()
        title = QLabel(tr('Take a photo of the page')); title.setStyleSheet('font-size:18px;font-weight:800;color:white;')
        self.info = QLabel(''); self.info.setObjectName('hint')
        head.addWidget(title); head.addStretch(); head.addWidget(self.info)
        root.addLayout(head)
        self.view = LiveView()
        root.addWidget(self.view, 1)
        self.hint = QLabel(tr('Lay the page flat on a table with good light. The green outline shows the sheet; '
                              'when it stays still the page is taken by itself.'))
        self.hint.setObjectName('hint'); self.hint.setWordWrap(True)
        root.addWidget(self.hint)

        bar = QHBoxLayout(); bar.setSpacing(10)
        self.next_cam = QPushButton('⟲  ' + tr('Other camera')); self.next_cam.clicked.connect(self._other_camera)
        self.auto_box = QCheckBox(tr('Take the page automatically'))
        self.auto_box.setChecked(self.settings.value('scan/auto_capture', True, type=bool))
        self.auto_box.toggled.connect(lambda v: (self.settings.setValue('scan/auto_capture', v), self.auto.reset()))
        self.undo = QPushButton(tr('Delete last')); self.undo.clicked.connect(self._undo)
        self.thumb = QLabel(); self.thumb.setFixedSize(46, 58)
        self.thumb.setStyleSheet('border:1px solid #31597F;border-radius:6px;background:#0E1F36;')
        self.thumb.setAlignment(Qt.AlignCenter)
        self.shutter = QPushButton(tr('Take')); self.shutter.setObjectName('shutter')
        self.shutter.clicked.connect(self.capture)
        self.done_btn = QPushButton(tr('Done')); self.done_btn.setObjectName('primary'); self.done_btn.clicked.connect(self.accept)
        cancel = QPushButton(tr('Cancel')); cancel.clicked.connect(self.reject)
        bar.addWidget(self.next_cam); bar.addWidget(self.auto_box); bar.addStretch()
        bar.addWidget(self.thumb); bar.addWidget(self.undo); bar.addSpacing(8)
        bar.addWidget(self.shutter); bar.addSpacing(8)
        bar.addStretch(); bar.addWidget(cancel); bar.addWidget(self.done_btn)
        root.addLayout(bar)

        self.timer = QTimer(self, interval=33, timeout=self._tick)
        QTimer.singleShot(60, self._start)
        self._sync()

    # ------------------------------------------------------------ camera
    def _start(self):
        self.view.message = tr('Opening the camera…')
        self.view.update()
        QTimer.singleShot(20, self._open)

    def _open(self):
        try:
            self.cap = open_camera(self.index)
        except Exception as exc:
            print(f'[Morphix] Camera failed: {exc}', flush=True)
            self.cap = None
        if self.cap is None and self.index:
            self.index = 0
            self.cap = open_camera(0)
        if self.cap is None:
            self.view.message = tr('The camera could not be opened.\n\n'
                                   'Check that no other app is using it and that Morphix is allowed to use the camera '
                                   '(macOS: System Settings → Privacy & Security → Camera; Windows: Settings → '
                                   'Privacy → Camera). You can also send photos from your phone instead.')
            self.view.update()
            self.shutter.setEnabled(False)
            return
        self.timer.start()
        self._sync()

    def _release(self):
        self.timer.stop()
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

    def _other_camera(self):
        self._release()
        self.index = self.index + 1
        self.cap = open_camera(self.index)
        if self.cap is None:
            self.index = 0
            self.cap = open_camera(0)
        self.settings.setValue('scan/camera', self.index)
        self.auto.reset()
        if self.cap is not None:
            self.timer.start()
        self._sync()

    def _tick(self):
        import cv2
        import scan_engine
        if self.cap is None:
            return
        ok, bgr = self.cap.read()
        if not ok or bgr is None:
            return
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        self._frame = rgb
        self._tick_n += 1
        trigger = False
        if self._tick_n % 5 == 1:                   # look for the sheet about 6 times a second
            small = rgb
            s = 640.0 / max(rgb.shape[:2])
            if s < 1:
                small = cv2.resize(rgb, (int(rgb.shape[1] * s), int(rgb.shape[0] * s)), interpolation=cv2.INTER_AREA)
            try:
                corners, found = scan_engine.find_document(small)
            except Exception:
                corners, found = scan_engine.full_corners(), False
            self._corners, self._found = (corners if found else None), found
            self._sharp = scan_engine.sharpness(small)
            if self.auto_box.isChecked():
                trigger = self.auto.update(corners, found, self._sharp, time.monotonic())
        self.view.flash = max(0.0, self.view.flash - 0.12)
        self.view.set_frame(np_rgb_to_qimage(rgb), self._corners, self._found, self._sharp,
                            self.auto.progress(time.monotonic()) if self.auto_box.isChecked() else 0.0)
        if trigger:
            self.capture()

    # ------------------------------------------------------------ shots
    def capture(self):
        import cv2
        if self._frame is None:
            return
        n = len(self.shots) + 1
        path = self.dir / f'page_{int(time.time() * 1000) % 10_000_000}_{n:02d}.jpg'
        cv2.imwrite(str(path), cv2.cvtColor(self._frame, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
        corners = self._corners
        self.shots.append((str(path), corners))
        self.auto.took(corners or [[0, 0], [1, 0], [1, 1], [0, 1]])
        self.view.flash = 1.0
        self.thumb.setPixmap(QPixmap.fromImage(np_rgb_to_qimage(self._frame)).scaled(
            44, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self._sync()
        if self.single:
            self.accept()

    def _undo(self):
        if self.shots:
            path, _ = self.shots.pop()
            try:
                Path(path).unlink()
            except OSError:
                pass
            if not self.shots:
                self.thumb.clear()
            self._sync()

    def _sync(self):
        n = len(self.shots)
        self.done_btn.setText(tr('Done · {n} page(s)', n=n) if n else tr('Done'))
        self.done_btn.setEnabled(bool(n))
        self.undo.setEnabled(bool(n))
        self.next_cam.setEnabled(True)
        self.info.setText(tr('Camera {n}', n=self.index + 1) + (f'  ·  {self._frame.shape[1]}×{self._frame.shape[0]}'
                                                               if self._frame is not None else ''))

    # ------------------------------------------------------------ closing
    def done_shots(self):
        return list(self.shots)

    def accept(self):
        self._release()
        super().accept()

    def reject(self):
        self._release()
        for path, _ in self.shots:
            try:
                Path(path).unlink()
            except OSError:
                pass
        self.shots = []
        super().reject()

    def closeEvent(self, e):
        self._release()
        super().closeEvent(e)
