"""Scanner window (Morphix 1.10): pages from photos, corners, looks and the finished document."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QPointF, QRectF, QSettings, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap, QBrush
from PySide6.QtWidgets import (QGridLayout, QToolButton, QSlider, QScrollArea, QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from i18n import tr, amp

IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff', '.heic', '.heif')

STYLE = """
QDialog { background:#0B1A2E; color:#EAF4FF; }
QLabel { color:#DCEBFC; background:transparent; }
QLabel#title { font-size:19px; font-weight:800; color:#FFFFFF; }
QLabel#hint { color:#93B2D3; font-size:12px; }
QLabel#section { color:#7FB4EE; font-size:11px; font-weight:800; letter-spacing:1px; }
QFrame#card { background:#112440; border:1px solid #284A70; border-radius:12px; }
QComboBox, QLineEdit { background:#152C49; border:1px solid #31597F; border-radius:8px; padding:6px 10px; color:#EAF4FF; }
QPushButton { color:#EAF4FF; background:#1A3555; border:1px solid #31597F; border-radius:9px; padding:7px 12px; font-weight:600; }
QPushButton:hover { background:#24496F; }
QPushButton:disabled { color:#6F89AA; }
QPushButton#primary { background:#247FE4; border-color:#55A3FB; color:white; padding:8px 18px; }
QPushButton#look { padding:9px 10px; text-align:left; }
QToolButton#look { background:#152C49; border:1px solid #31597F; border-radius:10px; padding:5px 4px 6px 4px; color:#EAF4FF; font-weight:600; font-size:12px; }
QToolButton#look:hover { background:#1E3D63; }
QToolButton#look:checked { background:#24518A; border:2px solid #4F9FF9; }
QPushButton#tool { padding:6px 12px; }
QPushButton#tool:checked { background:#24518A; border:2px solid #4F9FF9; }
QPushButton#swatch { padding:0; border-radius:12px; min-width:24px; max-width:24px; min-height:24px; max-height:24px; border:2px solid #31597F; }
QPushButton#swatch:checked { border:3px solid #FFFFFF; }
QPushButton#look:checked, QPushButton#mode:checked { background:#24518A; border:2px solid #4F9FF9; }
QPushButton#mode { padding:6px 14px; }
QListWidget { background:#0E1F36; border:1px solid #284A70; border-radius:12px; padding:6px; color:#DCEBFC; outline:none; }
QListWidget::item { border-radius:8px; padding:4px; margin:2px; }
QListWidget::item:selected { background:#24518A; }
QCheckBox { color:#DCEBFC; spacing:8px; }
"""

LOOKS = (('enhanced', 'Enhanced — recommended', 'Clean white paper, no shadows, colours kept.'),
         ('magic', 'Magic colour', 'Whiter paper and stronger colours — good for forms, stamps and coloured pens.'),
         ('original', 'Original colours', 'Straightened only, exactly as photographed.'),
         ('gray', 'Grayscale', 'Even grey tones — good for printing.'),
         ('bw', 'Black & white', 'Sharp black text on pure white — the smallest file.'),
         ('soft_bw', 'Soft black & white', 'Thinner ink and fewer dark patches — good for small print and photos.'),
         ('pencil', 'Pencil & light ink', 'Brings out faint pencil and pale ink on grey tones.'))


def np_to_qimage(arr):
    import numpy as np
    arr = np.ascontiguousarray(arr)
    if arr.ndim == 2:
        h, w = arr.shape
        return QImage(arr.data, w, h, w, QImage.Format_Grayscale8).copy()
    h, w, _ = arr.shape
    return QImage(arr.data, w, h, 3 * w, QImage.Format_RGB888).copy()


# ===================================================================== corners
class CornerEditor(QWidget):
    """The photo with the sheet's outline; drag a corner (a magnifier helps)."""
    changed = Signal()
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 420)
        self.setMouseTracking(True)
        self.image = None           # QImage of the (preview-size) photo
        self.corners = None         # 4 × [x, y] in 0..1
        self.drag = -1
        self.hover = -1

    def set_page(self, image, corners):
        self.image = image
        self.corners = [list(c) for c in corners] if corners else None
        self.drag = -1
        self.update()

    def _frame(self):
        if self.image is None or self.image.isNull():
            return QRectF()
        pad = 26
        avail = QRectF(self.rect()).adjusted(pad, pad, -pad, -pad)
        s = min(avail.width() / self.image.width(), avail.height() / self.image.height())
        w, h = self.image.width() * s, self.image.height() * s
        return QRectF(avail.center().x() - w / 2, avail.center().y() - h / 2, w, h)

    def _pt(self, i, frame=None):
        f = frame or self._frame()
        x, y = self.corners[i]
        return QPointF(f.left() + x * f.width(), f.top() + y * f.height())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor('#081426'))
        f = self._frame()
        if f.isNull():
            p.setPen(QColor('#7F9BC0'))
            p.drawText(self.rect(), Qt.AlignCenter, tr('Add photos of your documents to start.'))
            return
        p.drawImage(f, self.image)
        if not self.corners:
            return
        pts = [self._pt(i, f) for i in range(4)]
        outside = QPainterPath(); outside.addRect(f)
        inside = QPainterPath(); inside.moveTo(pts[0])
        for q in pts[1:]:
            inside.lineTo(q)
        inside.closeSubpath()
        p.fillPath(outside.subtracted(inside), QColor(4, 10, 22, 150))
        p.setPen(QPen(QColor('#4FA3FF'), 2.4))
        p.setBrush(QColor(79, 163, 255, 28))
        p.drawPath(inside)
        for i, q in enumerate(pts):
            r = 11 if i in (self.drag, self.hover) else 9
            p.setPen(QPen(QColor('#FFFFFF'), 2.5))
            p.setBrush(QColor('#2F8CF5'))
            p.drawEllipse(q, r, r)
        if self.drag >= 0:
            self._loupe(p, f, pts[self.drag])

    def _loupe(self, p, f, at):
        """Magnified view under the finger/pointer, so the corner lands exactly on the paper's tip."""
        size, zoom = 120, 3.0
        cx = (at.x() - f.left()) / f.width() * self.image.width()
        cy = (at.y() - f.top()) / f.height() * self.image.height()
        src_w = size / zoom * self.image.width() / f.width()
        src = QRectF(cx - src_w / 2, cy - src_w / 2, src_w, src_w)
        box = QRectF(at.x() - size / 2, at.y() - size - 34, size, size)
        if box.top() < 4:
            box.moveTop(at.y() + 34)
        box.moveLeft(min(max(4, box.left()), self.width() - size - 4))
        clip = QPainterPath(); clip.addEllipse(box)
        p.save()
        p.setClipPath(clip)
        p.fillRect(box, QColor('#081426'))
        p.drawImage(box, self.image, src)
        p.restore()
        p.setPen(QPen(QColor('#FFFFFF'), 3)); p.setBrush(Qt.NoBrush)
        p.drawEllipse(box)
        c = box.center()
        p.setPen(QPen(QColor('#4FA3FF'), 1.5))
        p.drawLine(QPointF(c.x() - 10, c.y()), QPointF(c.x() + 10, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - 10), QPointF(c.x(), c.y() + 10))

    def _nearest(self, pos):
        if not self.corners:
            return -1
        f = self._frame()
        best, dist = -1, 30.0
        for i in range(4):
            d = (self._pt(i, f) - QPointF(pos)).manhattanLength()
            if d < dist:
                best, dist = i, d
        return best

    def mousePressEvent(self, e):
        self.drag = self._nearest(e.position())
        self.update()

    def mouseMoveEvent(self, e):
        if self.drag < 0:
            h = self._nearest(e.position())
            if h != self.hover:
                self.hover = h
                self.setCursor(Qt.OpenHandCursor if h >= 0 else Qt.ArrowCursor)
                self.update()
            return
        f = self._frame()
        x = min(1.0, max(0.0, (e.position().x() - f.left()) / f.width()))
        y = min(1.0, max(0.0, (e.position().y() - f.top()) / f.height()))
        self.corners[self.drag] = [x, y]
        self.changed.emit()
        self.update()

    def mouseReleaseEvent(self, _):
        if self.drag >= 0:
            self.drag = -1
            self.update()
            self.finished.emit()


class ResultView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = None

    def set_image(self, image):
        self.image = image
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor('#081426'))
        if self.image is None:
            return
        pad = 26
        avail = QRectF(self.rect()).adjusted(pad, pad, -pad, -pad)
        s = min(avail.width() / self.image.width(), avail.height() / self.image.height())
        w, h = self.image.width() * s, self.image.height() * s
        r = QRectF(avail.center().x() - w / 2, avail.center().y() - h / 2, w, h)
        p.fillRect(r.adjusted(4, 6, 4, 6), QColor(0, 0, 0, 90))
        p.drawImage(r, self.image)


class EditView(QWidget):
    """The finished page; draw on it with the pen, highlighter or eraser, or drag a rectangle to crop."""
    stroke = Signal(dict)
    crop_done = Signal(tuple)

    COLORS = {'black': '#141414', 'blue': '#1E50DC', 'red': '#D72323', 'green': '#149640', 'yellow': '#FFE828',
              'pink': '#FF78BE'}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 420)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.image = None
        self.tool = 'pen'            # pen · hi · erase · crop
        self.color = 'red'
        self.size = 4                # 1…12
        self.pts = []                # the stroke being drawn, 0..1 inside the page
        self.crop_box = None             # the crop being dragged: (x0, y0, x1, y1)
        self.hover = None

    def set_image(self, image):
        self.image = image
        self.pts, self.crop_box = [], None
        self.update()

    def width_fraction(self):
        if self.tool == 'pen':
            return 0.0018 * self.size + 0.0012
        if self.tool == 'hi':
            return 0.010 + 0.0035 * self.size
        return 0.008 + 0.005 * self.size       # eraser

    def _frame(self):
        if self.image is None or self.image.isNull():
            return QRectF()
        pad = 26
        avail = QRectF(self.rect_()).adjusted(pad, pad, -pad, -pad)
        sc = min(avail.width() / self.image.width(), avail.height() / self.image.height())
        w, h = self.image.width() * sc, self.image.height() * sc
        return QRectF(avail.center().x() - w / 2, avail.center().y() - h / 2, w, h)

    def rect_(self):
        return QRectF(0, 0, self.width(), self.height())

    def _norm(self, pos):
        f = self._frame()
        if f.isNull():
            return None
        return (min(1.0, max(0.0, (pos.x() - f.left()) / f.width())), min(1.0, max(0.0, (pos.y() - f.top()) / f.height())))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect_(), QColor('#081426'))
        f = self._frame()
        if f.isNull():
            return
        p.drawImage(f, self.image)
        if self.pts and self.tool != 'crop':
            colour = QColor('#FFFFFF') if self.tool == 'erase' else QColor(self.COLORS.get(self.color, '#141414'))
            if self.tool == 'hi':
                colour.setAlpha(120)
            pen = QPen(colour, self.width_fraction() * f.width(), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            pts = [QPointF(f.left() + x * f.width(), f.top() + y * f.height()) for x, y in self.pts]
            if len(pts) == 1:
                p.drawPoint(pts[0])
            for a, b in zip(pts, pts[1:]):
                p.drawLine(a, b)
        if self.tool != 'crop' and self.hover is not None and not self.pts:
            r = self.width_fraction() * f.width() / 2
            p.setPen(QPen(QColor('#FFFFFF'), 1.5)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(f.left() + self.hover[0] * f.width(), f.top() + self.hover[1] * f.height()), r, r)
        if self.crop_box:
            x0, y0, x1, y1 = self.crop_box
            box = QRectF(f.left() + min(x0, x1) * f.width(), f.top() + min(y0, y1) * f.height(),
                         abs(x1 - x0) * f.width(), abs(y1 - y0) * f.height())
            outside = QPainterPath(); outside.addRect(f)
            inside = QPainterPath(); inside.addRect(box)
            p.fillPath(outside.subtracted(inside), QColor(4, 10, 22, 165))
            p.setPen(QPen(QColor('#4FA3FF'), 2.4, Qt.DashLine)); p.setBrush(Qt.NoBrush)
            p.drawRect(box)

    def mousePressEvent(self, e):
        pt = self._norm(e.position())
        if pt is None or e.button() != Qt.LeftButton:
            return
        if self.tool == 'crop':
            self.crop_box = (pt[0], pt[1], pt[0], pt[1])
        else:
            self.pts = [pt]
        self.update()

    def mouseMoveEvent(self, e):
        pt = self._norm(e.position())
        self.hover = pt
        if pt is None:
            return
        if self.crop_box:
            self.crop_box = (self.crop_box[0], self.crop_box[1], pt[0], pt[1])
        elif self.pts:
            last = self.pts[-1]
            if abs(pt[0] - last[0]) + abs(pt[1] - last[1]) > 0.0015:
                self.pts.append(pt)
        self.update()

    def leaveEvent(self, _):
        self.hover = None
        self.update()

    def mouseReleaseEvent(self, e):
        if self.crop_box:
            x0, y0, x1, y1 = self.crop_box
            self.crop_box = None
            if abs(x1 - x0) > 0.03 and abs(y1 - y0) > 0.03:
                self.crop_done.emit((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
            self.update()
        elif self.pts:
            pts, self.pts = self.pts, []
            self.stroke.emit({'t': self.tool, 'c': self.color, 'w': self.width_fraction(), 'p': pts})
            self.update()


# ===================================================================== window
class ScanDialog(QDialog):
    def __init__(self, paths=(), parent=None):
        super().__init__(parent)
        import scan_engine
        self.engine = scan_engine
        self.settings = QSettings('Morphix', 'Morphix')
        self.setWindowTitle(tr('Morphix · Scan documents'))
        self.setStyleSheet(STYLE)
        self.resize(1320, 860)
        self.setMinimumSize(1100, 700)
        self.setAcceptDrops(True)
        self.pages = []             # dicts: id, path, corners, rotation, filter, found
        self._next_id = 0
        self.cache = {}             # path → preview numpy image
        self.current = -1
        self._pending = []
        self._detect_timer = QTimer(self, interval=0, timeout=self._detect_next)
        self._preview_timer = QTimer(self, singleShot=True, interval=90, timeout=self._refresh_result)
        self._look_timer = QTimer(self, singleShot=True, interval=320, timeout=self._refresh_looks)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(10)
        title = QLabel(tr('Scan documents')); title.setObjectName('title')
        hint = QLabel(tr('Photos of paper become clean, straight pages. Morphix finds each sheet\'s corners — '
                         'drag a corner to fix it. Everything stays on this computer.'))
        hint.setObjectName('hint'); hint.setWordWrap(True)
        root.addWidget(title); root.addWidget(hint)

        body = QHBoxLayout(); body.setSpacing(14)
        root.addLayout(body, 1)

        # ---------------- pages
        left = QVBoxLayout(); left.setSpacing(8)
        lab = QLabel(tr('PAGES')); lab.setObjectName('section'); left.addWidget(lab)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setFlow(QListWidget.TopToBottom)
        self.list.setWrapping(False)
        self.list.setIconSize(QSize(140, 180))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMovement(QListWidget.Snap)
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setDefaultDropAction(Qt.MoveAction)
        self.list.setSpacing(4)
        self.list.setFixedWidth(200)
        self.list.currentRowChanged.connect(self._select)
        self.list.model().rowsMoved.connect(self._reordered)
        left.addWidget(self.list, 1)
        cam = QPushButton('📷  ' + tr('Take photos')); cam.setObjectName('primary'); cam.clicked.connect(self._camera)
        cam.setToolTip(tr('Use this computer\'s camera: the sheet\'s edges are shown live and each page is taken by itself.'))
        add = QPushButton('＋  ' + tr('Add photos')); add.clicked.connect(self._add_photos)
        add.setToolTip(tr('Choose several pictures at once, or drop them on this window. They become one PDF.'))
        phone = QPushButton('📱  ' + tr('From my phone')); phone.clicked.connect(self._from_phone)
        left.addWidget(cam); left.addWidget(add); left.addWidget(phone)
        body.addLayout(left)

        # ---------------- editor
        mid = QVBoxLayout(); mid.setSpacing(8)
        modes = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        for i, text in enumerate((amp(tr('Adjust corners')), amp(tr('Result')), amp(tr('Mark up & crop')))):
            b = QPushButton(text); b.setObjectName('mode'); b.setCheckable(True)
            self.mode_group.addButton(b, i); modes.addWidget(b)
        self.mode_group.button(1).setChecked(True)
        self.mode_group.idClicked.connect(self._mode)
        modes.addStretch()
        self.page_label = QLabel(''); self.page_label.setObjectName('hint')
        modes.addWidget(self.page_label)
        mid.addLayout(modes)
        self.stack = QStackedWidget()
        self.editor = CornerEditor()
        self.result = ResultView()
        self.edit_view = EditView()
        self.stack.addWidget(self.editor); self.stack.addWidget(self.result); self.stack.addWidget(self.edit_view)
        self.stack.setCurrentIndex(1)
        self.edit_view.stroke.connect(self._stroke)
        self.edit_view.crop_done.connect(self._crop_done)
        self.editor.changed.connect(lambda: self._preview_timer.start())
        self.editor.finished.connect(self._corners_done)
        mid.addWidget(self.stack, 1)
        self.edit_bar = self._build_edit_bar()
        mid.addWidget(self.edit_bar)
        tools = QHBoxLayout()
        self.btn_auto = QPushButton('✦  ' + tr('Find edges')); self.btn_auto.clicked.connect(self._auto)
        self.btn_full = QPushButton('▢  ' + tr('Whole photo')); self.btn_full.clicked.connect(self._whole)
        self.btn_left = QPushButton('⟲'); self.btn_left.clicked.connect(lambda: self._rotate(-90))
        self.btn_right = QPushButton('⟳'); self.btn_right.clicked.connect(lambda: self._rotate(90))
        self.btn_fliph = QPushButton('⇋'); self.btn_fliph.setToolTip(tr('Mirror left ↔ right'))
        self.btn_fliph.clicked.connect(lambda: self._flip('flip_h'))
        self.btn_flipv = QPushButton('⇅'); self.btn_flipv.setToolTip(tr('Mirror top ↔ bottom'))
        self.btn_flipv.clicked.connect(lambda: self._flip('flip_v'))
        self.btn_left.setToolTip(tr('Turn left')); self.btn_right.setToolTip(tr('Turn right'))
        self.btn_dup = QPushButton('⧉  ' + tr('Copy page')); self.btn_dup.clicked.connect(self._duplicate)
        self.btn_retake = QPushButton('📷  ' + tr('Retake')); self.btn_retake.clicked.connect(self._retake)
        self.btn_retake.setToolTip(tr('Take this page again with the camera.'))
        self.btn_del = QPushButton('🗑  ' + tr('Remove page')); self.btn_del.clicked.connect(self._delete)
        for b in (self.btn_auto, self.btn_full, self.btn_left, self.btn_right, self.btn_fliph, self.btn_flipv):
            tools.addWidget(b)
        tools.addStretch()
        mid.addLayout(tools)
        tools2 = QHBoxLayout()
        for b in (self.btn_dup, self.btn_retake):
            tools2.addWidget(b)
        tools2.addStretch(); tools2.addWidget(self.btn_del)
        mid.addLayout(tools2)
        body.addLayout(mid, 1)

        # ---------------- options
        side = QFrame(); side.setObjectName('card')
        opts = QVBoxLayout(side); opts.setContentsMargins(14, 14, 14, 14); opts.setSpacing(8)
        lab = QLabel(tr('LOOK')); lab.setObjectName('section'); opts.addWidget(lab)
        self.look_group = QButtonGroup(self)
        grid = QGridLayout(); grid.setSpacing(6)
        self.look_buttons = {}
        for n, (key, text, about) in enumerate(LOOKS):
            b = QToolButton(); b.setObjectName('look'); b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(132, 94))
            b.setText(amp(tr(text.split(' — ')[0])))
            b.setProperty('key', key); b.setToolTip(tr(about))
            b.setMinimumWidth(148)
            self.look_group.addButton(b)
            self.look_buttons[key] = b
            grid.addWidget(b, n // 2, n % 2)
        opts.addLayout(grid)
        self.look_group.buttonClicked.connect(self._look)
        self.look_about = QLabel(''); self.look_about.setObjectName('hint'); self.look_about.setWordWrap(True)
        opts.addWidget(self.look_about)
        self.all_pages = QCheckBox(tr('Use this look for every page'))
        self.all_pages.setChecked(True)
        opts.addWidget(self.all_pages)
        opts.addSpacing(6)
        lab = QLabel(tr('FINE TUNING')); lab.setObjectName('section'); opts.addWidget(lab)
        self.sliders = {}
        for key, text, lo, hi in (('brightness', 'Brightness', -60, 60), ('contrast', 'Contrast', -60, 60),
                                  ('sharpen', 'Sharpness', 0, 100), ('fine', 'Straighten (°)', -20, 20)):
            row = QHBoxLayout()
            name = QLabel(tr(text)); name.setMinimumWidth(92)
            slider = QSlider(Qt.Horizontal); slider.setRange(lo, hi); slider.setValue(0)
            slider.setProperty('key', key)
            value = QLabel('0'); value.setMinimumWidth(30); value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            slider.valueChanged.connect(lambda v, k=key, lab=value: self._tune(k, v, lab))
            row.addWidget(name); row.addWidget(slider, 1); row.addWidget(value)
            opts.addLayout(row)
            self.sliders[key] = (slider, value)
        reset = QPushButton(tr('Reset fine tuning')); reset.clicked.connect(self._reset_tuning)
        opts.addWidget(reset)
        self.straighten = QCheckBox(tr('Straighten the text automatically'))
        self.straighten.setChecked(self.settings.value('scan/straighten', True, type=bool))
        self.trim = QCheckBox(tr('Trim empty margins'))
        self.trim.setChecked(self.settings.value('scan/trim', False, type=bool))
        for box in (self.straighten, self.trim):
            box.toggled.connect(lambda _=None: self._after_tuning(all_pages=True))
            opts.addWidget(box)
        opts.addSpacing(8)
        lab = QLabel(tr('DOCUMENT')); lab.setObjectName('section'); opts.addWidget(lab)
        self.name = QLineEdit(tr('Scan') + ' ' + datetime.now().strftime('%Y-%m-%d %H.%M'))
        opts.addWidget(QLabel(tr('File name'))); opts.addWidget(self.name)
        self.size = QComboBox()
        for key, text in (('a4', 'A4'), ('a5', 'A5'), ('letter', 'Letter'), ('legal', 'Legal'), ('fit', tr('Same shape as the photo'))):
            self.size.addItem(text, key)
        self.size.setCurrentIndex(max(0, self.size.findData(self.settings.value('scan/size', 'a4'))))
        opts.addWidget(QLabel(tr('Page size'))); opts.addWidget(self.size)
        self.quality = QComboBox()
        for key, text in (('high', 'High — for printing'), ('balanced', 'Balanced — recommended'),
                          ('small', 'Small — for email and online forms')):
            self.quality.addItem(tr(text), key)
        self.quality.setCurrentIndex(max(0, self.quality.findData(self.settings.value('scan/quality', 'balanced'))))
        opts.addWidget(QLabel(tr('Quality'))); opts.addWidget(self.quality)
        self.margin = QComboBox()
        for key, text in (('none', 'No margin'), ('small', 'Small margin'), ('normal', 'Normal margin')):
            self.margin.addItem(tr(text), key)
        self.margin.setCurrentIndex(max(0, self.margin.findData(self.settings.value('scan/margin', 'none'))))
        opts.addWidget(QLabel(tr('Margins'))); opts.addWidget(self.margin)
        self.output = QComboBox()
        self.output.addItem(tr('One PDF'), 'pdf')
        self.output.addItem(tr('Pictures (one per page)'), 'images')
        self.output.addItem(tr('Text file (recognized text)'), 'text')
        opts.addWidget(QLabel(tr('Save as'))); opts.addWidget(self.output)
        opts.addSpacing(4)
        self.ocr = QCheckBox(tr('Searchable text (Arabic + English)'))
        self.ocr.setChecked(self.settings.value('scan/ocr', True, type=bool))
        self.id_card = QCheckBox(tr('ID card: both sides on one page'))
        self.id_card.setToolTip(tr('Pages 1 and 2 go on one sheet at the real card size — ready to print.'))
        opts.addWidget(self.ocr); opts.addWidget(self.id_card)
        self.output.currentIndexChanged.connect(self._output_changed)
        opts.addStretch()
        scroll = QScrollArea(); scroll.setWidget(side); scroll.setWidgetResizable(True)
        scroll.setFixedWidth(336); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body.addWidget(scroll)

        # ---------------- footer
        foot = QHBoxLayout()
        self.summary = QLabel(''); self.summary.setObjectName('hint')
        foot.addWidget(self.summary, 1)
        cancel = QPushButton(tr('Cancel')); cancel.clicked.connect(self.reject)
        self.save = QPushButton(tr('Save the scan')); self.save.setObjectName('primary')
        self.save.clicked.connect(self._accept)
        foot.addWidget(cancel); foot.addWidget(self.save)
        root.addLayout(foot)

        self.add_paths(paths)
        self._sync_buttons()

    # ------------------------------------------------------------- pages
    def add_paths(self, paths, corners=None):
        corners = corners or {}
        default_look = str(self.settings.value('scan/look', 'enhanced'))
        if default_look not in self.engine.FILTERS:
            default_look = 'enhanced'
        look = self.pages[self.current]['filter'] if 0 <= self.current < len(self.pages) else default_look
        first_new = len(self.pages)
        for path in paths:
            if not str(path).lower().endswith(IMAGE_EXT) or not Path(path).is_file():
                continue
            self._next_id += 1
            known = corners.get(str(path))
            page = {'id': self._next_id, 'path': str(path), 'corners': known or self.engine.full_corners(), 'rotation': 0,
                    'filter': look, 'found': True if known else None, 'adjust': {}, 'fine': 0.0,
                    'flip_h': False, 'flip_v': False, 'crop': None, 'marks': [], 'marks_key': None}
            self.pages.append(page)
            item = QListWidgetItem(f'{len(self.pages)}')
            item.setData(Qt.UserRole, page['id'])
            item.setTextAlignment(Qt.AlignHCenter)
            self.list.addItem(item)
            if not known:
                self._pending.append(page)
            self._update_thumb(page)
        if self._pending:
            self._detect_timer.start()
        if first_new < len(self.pages):
            self.list.setCurrentRow(first_new)
        self._sync_buttons()

    def _preview_source(self, path):
        arr = self.cache.get(path)
        if arr is None:
            arr = self.engine.load_rgb(path, max_side=1600)
            self.cache[path] = arr
        return arr

    def _detect_next(self):
        """Find each sheet in the background of the event loop, one photo at a time."""
        while self._pending:
            page = self._pending.pop(0)
            if page not in self.pages:
                continue
            try:
                corners, found = self.engine.find_document(self._preview_source(page['path']))
            except Exception:
                corners, found = self.engine.full_corners(), False
            page['corners'], page['found'] = corners, found
            self._update_thumb(page)
            if self.current >= 0 and self.pages[self.current] is page:
                self._select(self.current)
            return
        self._detect_timer.stop()
        self._sync_buttons()

    def _geo_key(self, page):
        """What the page's shape depends on. Pen strokes belong to one shape; change it and they are dropped."""
        return (tuple(round(v, 4) for c in page['corners'] for v in c), page['rotation'] % 360, bool(page.get('flip_h')),
                bool(page.get('flip_v')), round(float(page.get('fine') or 0), 2), tuple(page['crop'] or ()),
                self.straighten.isChecked(), self.trim.isChecked())

    def _check_marks(self, page):
        if page.get('marks') and page.get('marks_key') != self._geo_key(page):
            page['marks'] = []
            self.summary.setText(tr('Pen strokes were removed because the page was cropped, turned or straightened.'))

    def _render(self, page, max_side=900):
        src = self._preview_source(page['path'])
        self._check_marks(page)
        settings = {**page, 'straighten': self.straighten.isChecked(), 'trim': self.trim.isChecked()}
        return np_to_qimage(self.engine.render_page(src, settings, max_side=max_side))

    def _update_thumb(self, page):
        row = self.pages.index(page)
        item = self._item_for(page)
        if item is None:
            return
        try:
            img = self._render(page, max_side=420)
            pix = QPixmap.fromImage(img).scaled(140, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            item.setIcon(QIcon(pix))
        except Exception as exc:
            print(f'[Morphix] Scan preview failed: {exc}', flush=True)
        item.setText(str(row + 1))

    def _item_for(self, page):
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == page['id']:
                return self.list.item(i)
        return None

    def _reordered(self, *_):
        by_id = {p['id']: p for p in self.pages}
        self.pages = [by_id[self.list.item(i).data(Qt.UserRole)] for i in range(self.list.count())]
        for i in range(self.list.count()):
            self.list.item(i).setText(str(i + 1))
        self.current = self.list.currentRow()
        self._sync_buttons()

    def _select(self, row):
        self.current = row
        if not 0 <= row < len(self.pages):
            self.editor.set_page(None, None)
            self.result.set_image(None)
            self._sync_buttons()
            return
        page = self.pages[row]
        src = self._preview_source(page['path'])
        self.editor.set_page(np_to_qimage(src), page['corners'])
        for b in self.look_group.buttons():
            b.setChecked(b.property('key') == page['filter'])
        self._sync_edit_bar()
        self._about_look(page['filter'])
        self._load_sliders(page)
        self._refresh_result()
        self._sync_buttons()

    def _load_sliders(self, page):
        values = {**page.get('adjust', {}), 'fine': page.get('fine', 0.0) * 2}
        for key, (slider, label) in self.sliders.items():
            slider.blockSignals(True)
            slider.setValue(int(values.get(key, 0)))
            slider.blockSignals(False)
            label.setText(self._slider_text(key, slider.value()))

    @staticmethod
    def _slider_text(key, v):
        return f'{v / 2:g}' if key == 'fine' else str(v)

    def _tune(self, key, value, label):
        label.setText(self._slider_text(key, value))
        targets = self.pages if (self.all_pages.isChecked() and key != 'fine') else (
            [self.pages[self.current]] if 0 <= self.current < len(self.pages) else [])
        for page in targets:
            if key == 'fine':
                page['fine'] = value / 2.0
            else:
                page.setdefault('adjust', {})[key] = value
        self._preview_timer.start()
        self._thumb_timer = getattr(self, '_thumb_timer', None) or QTimer(self, singleShot=True, interval=400,
                                                                          timeout=self._refresh_thumbs)
        self._thumb_timer.start()

    def _refresh_thumbs(self):
        for page in self.pages:
            self._update_thumb(page)

    def _reset_tuning(self):
        for page in (self.pages if self.all_pages.isChecked() else
                     [self.pages[self.current]] if 0 <= self.current < len(self.pages) else []):
            page['adjust'] = {}
            page['fine'] = 0.0
        if 0 <= self.current < len(self.pages):
            self._load_sliders(self.pages[self.current])
        self._refresh_result()
        self._refresh_thumbs()

    def _after_tuning(self, all_pages=False):
        self._refresh_result()
        self._refresh_thumbs()

    def _refresh_result(self):
        if not 0 <= self.current < len(self.pages):
            return
        page = self.pages[self.current]
        if self.editor.corners:
            page['corners'] = [list(c) for c in self.editor.corners]
        try:
            image = self._render(page, max_side=1100)
            self.result.set_image(image)
            if self.stack.currentIndex() == 2:
                self.edit_view.set_image(image)
        except Exception as exc:
            print(f'[Morphix] Scan preview failed: {exc}', flush=True)
        self._sync_edit_bar()
        self._look_timer.start()

    def _corners_done(self):
        self._refresh_result()
        self._update_thumb(self.pages[self.current])

    def _mode(self, index):
        self.stack.setCurrentIndex(index)
        self.edit_bar.setVisible(index == 2)
        if index == 2 and 0 <= self.current < len(self.pages):
            self.edit_view.set_image(self._render(self.pages[self.current], max_side=1100))
        self._sync_edit_bar()

    # ------------------------------------------------------------- looks with pictures
    def _refresh_looks(self):
        """Every look as a small picture of THIS page, so the choice is made by eye."""
        if not 0 <= self.current < len(self.pages):
            for b in self.look_buttons.values():
                b.setIcon(QIcon())
            return
        page = self.pages[self.current]
        try:
            settings = {**page, 'straighten': self.straighten.isChecked(), 'trim': self.trim.isChecked()}
            previews = self.engine.look_previews(self._preview_source(page['path']), settings)
        except Exception as exc:
            print(f'[Morphix] Look previews failed: {exc}', flush=True)
            return
        for key, arr in previews.items():
            image = np_to_qimage(arr)
            tile = QPixmap(132, 94); tile.fill(QColor('#0B1A2E'))
            pix = QPixmap.fromImage(image).scaled(124, 86, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            painter = QPainter(tile)
            painter.drawPixmap((132 - pix.width()) // 2, (94 - pix.height()) // 2, pix)
            painter.end()
            self.look_buttons[key].setIcon(QIcon(tile))

    # ------------------------------------------------------------- camera
    def _camera(self):
        from scan_camera import CameraDialog
        dialog = CameraDialog(self)
        if dialog.exec() and dialog.done_shots():
            shots = dialog.done_shots()
            self.add_paths([p for p, _ in shots], corners={p: c for p, c in shots if c})

    def _retake(self):
        if not 0 <= self.current < len(self.pages):
            return
        from scan_camera import CameraDialog
        dialog = CameraDialog(self, single=True)
        if dialog.exec() and dialog.done_shots():
            path, corners = dialog.done_shots()[0]
            page = self.pages[self.current]
            self.cache.pop(page['path'], None)
            page.update({'path': path, 'rotation': 0, 'flip_h': False, 'flip_v': False, 'crop': None, 'marks': [],
                         'marks_key': None, 'fine': 0.0})
            if corners:
                page['corners'], page['found'] = corners, True
            else:
                page['corners'], page['found'] = self.engine.full_corners(), None
                self._pending.append(page)
                self._detect_timer.start()
            self._select(self.current)
            self._update_thumb(page)

    def _flip(self, key):
        if 0 <= self.current < len(self.pages):
            page = self.pages[self.current]
            page[key] = not page.get(key)
            self._refresh_result()
            self._update_thumb(page)

    def _duplicate(self):
        if not 0 <= self.current < len(self.pages):
            return
        row = self.current
        src = self.pages[row]
        self._next_id += 1
        page = {**src, 'id': self._next_id, 'corners': [list(c) for c in src['corners']],
                'adjust': dict(src.get('adjust') or {}), 'marks': [dict(m) for m in src.get('marks') or []]}
        self.pages.insert(row + 1, page)
        item = QListWidgetItem('')
        item.setData(Qt.UserRole, page['id'])
        item.setTextAlignment(Qt.AlignHCenter)
        self.list.insertItem(row + 1, item)
        for i in range(self.list.count()):
            self.list.item(i).setText(str(i + 1))
        self._update_thumb(page)
        self.list.setCurrentRow(row + 1)

    # ------------------------------------------------------------- mark up & crop
    def _build_edit_bar(self):
        bar = QFrame(); bar.setObjectName('card')
        outer = QVBoxLayout(bar); outer.setContentsMargins(10, 8, 10, 8); outer.setSpacing(6)
        lay = QHBoxLayout(); lay.setSpacing(6)
        outer.addLayout(lay)
        self.tool_group = QButtonGroup(self)
        self.tool_buttons = {}
        for key, text, tip in (('pen', '✎  ' + tr('Pen'), tr('Write or draw on the page.')),
                               ('hi', '▮  ' + tr('Highlighter'), tr('Highlight text; the writing stays readable.')),
                               ('erase', '⌫  ' + tr('Eraser'), tr('Paint over something in white: a name, a number, a stain.')),
                               ('crop', '⛶  ' + tr('Crop'), tr('Drag a rectangle and keep only that part.'))):
            b = QPushButton(text); b.setObjectName('tool'); b.setCheckable(True); b.setToolTip(tip)
            b.clicked.connect(lambda _=False, k=key: self._pick_tool(k))
            self.tool_group.addButton(b); self.tool_buttons[key] = b
            lay.addWidget(b)
        self.tool_buttons['pen'].setChecked(True)
        lay.addSpacing(6)
        self.swatch_group = QButtonGroup(self)
        self.swatches = {}
        for key, hexcolor in EditView.COLORS.items():
            b = QPushButton(); b.setObjectName('swatch'); b.setCheckable(True)
            b.setStyleSheet(f'QPushButton#swatch {{ background:{hexcolor}; }}')
            b.clicked.connect(lambda _=False, k=key: self._pick_color(k))
            self.swatch_group.addButton(b); self.swatches[key] = b
            lay.addWidget(b)
        self.swatches['red'].setChecked(True)
        lay.addSpacing(6)
        lay.addWidget(QLabel(tr('Size')))
        self.size_slider = QSlider(Qt.Horizontal); self.size_slider.setRange(1, 12); self.size_slider.setValue(4)
        self.size_slider.setFixedWidth(90)
        self.size_slider.valueChanged.connect(lambda v: setattr(self.edit_view, 'size', v))
        lay.addWidget(self.size_slider)
        lay.addStretch()
        lay2 = QHBoxLayout(); lay2.setSpacing(6)
        outer.addLayout(lay2)
        hint = QLabel(tr('Pen strokes belong to the page as it is now; if you turn it or change the corners they are removed.'))
        hint.setObjectName('hint'); hint.setWordWrap(True)
        lay2.addWidget(hint, 1)
        self.btn_undo = QPushButton('↶  ' + tr('Undo')); self.btn_undo.clicked.connect(self._undo_mark)
        self.btn_clear = QPushButton(tr('Clear marks')); self.btn_clear.clicked.connect(self._clear_marks)
        self.btn_uncrop = QPushButton(tr('Reset crop')); self.btn_uncrop.clicked.connect(self._reset_crop)
        for b in (self.btn_undo, self.btn_clear, self.btn_uncrop):
            lay2.addWidget(b)
        bar.setVisible(False)
        return bar

    def _pick_tool(self, key):
        self.edit_view.tool = key
        for k, b in self.swatches.items():
            b.setEnabled(key in ('pen', 'hi'))
        self.edit_view.update()

    def _pick_color(self, key):
        self.edit_view.color = key

    def _sync_edit_bar(self):
        page = self.pages[self.current] if 0 <= self.current < len(self.pages) else None
        self.btn_undo.setEnabled(bool(page and page.get('marks')))
        self.btn_clear.setEnabled(bool(page and page.get('marks')))
        self.btn_uncrop.setEnabled(bool(page and page.get('crop')))

    def _stroke(self, stroke):
        if not 0 <= self.current < len(self.pages):
            return
        page = self.pages[self.current]
        self._check_marks(page)
        page.setdefault('marks', []).append(stroke)
        page['marks_key'] = self._geo_key(page)
        self._after_edit(page)

    def _undo_mark(self):
        if 0 <= self.current < len(self.pages) and self.pages[self.current].get('marks'):
            self.pages[self.current]['marks'].pop()
            self._after_edit(self.pages[self.current])

    def _clear_marks(self):
        if 0 <= self.current < len(self.pages):
            self.pages[self.current]['marks'] = []
            self._after_edit(self.pages[self.current])

    def _crop_done(self, rect):
        if not 0 <= self.current < len(self.pages):
            return
        page = self.pages[self.current]
        old = page.get('crop') or (0.0, 0.0, 1.0, 1.0)
        w, h = old[2] - old[0], old[3] - old[1]
        page['crop'] = (old[0] + rect[0] * w, old[1] + rect[1] * h, old[0] + rect[2] * w, old[1] + rect[3] * h)
        self._after_edit(page)

    def _reset_crop(self):
        if 0 <= self.current < len(self.pages):
            self.pages[self.current]['crop'] = None
            self._after_edit(self.pages[self.current])

    def _after_edit(self, page):
        self._refresh_result()
        self._update_thumb(page)

    def _auto(self):
        if 0 <= self.current < len(self.pages):
            page = self.pages[self.current]
            page['corners'], page['found'] = self.engine.find_document(self._preview_source(page['path']))
            if not page['found']:
                QMessageBox.information(self, tr('Scan documents'),
                                        tr('No clear sheet edges were found in this photo, so the whole photo is '
                                           'used. Drag the corners to the paper\'s tips.'))
            self._select(self.current)
            self._update_thumb(page)

    def _whole(self):
        if 0 <= self.current < len(self.pages):
            page = self.pages[self.current]
            page['corners'] = self.engine.full_corners()
            self._select(self.current)
            self._update_thumb(page)

    def _rotate(self, deg):
        if 0 <= self.current < len(self.pages):
            page = self.pages[self.current]
            page['rotation'] = (page['rotation'] + deg) % 360
            self._refresh_result()
            self._update_thumb(page)

    def _delete(self):
        if not 0 <= self.current < len(self.pages):
            return
        page = self.pages.pop(self.current)
        if page in self._pending:
            self._pending.remove(page)
        self.list.takeItem(self.current)
        for i in range(self.list.count()):
            self.list.item(i).setText(str(i + 1))
        self._select(self.list.currentRow())

    def _look(self, button):
        key = button.property('key')
        targets = self.pages if self.all_pages.isChecked() else (
            [self.pages[self.current]] if 0 <= self.current < len(self.pages) else [])
        for page in targets:
            page['filter'] = key
            self._update_thumb(page)
        self.settings.setValue('scan/look', key)
        self._about_look(key)
        self._refresh_result()

    def _about_look(self, key):
        self.look_about.setText(next((tr(a) for k, _, a in LOOKS if k == key), ''))

    def _output_changed(self):
        kind = self.output.currentData()
        pdf = kind == 'pdf'
        for w in (self.ocr, self.id_card, self.size, self.margin):
            w.setEnabled(pdf)
        self._sync_buttons()

    def _add_photos(self):
        start = self.settings.value('scan/last_folder', str(Path.home()))
        paths, _ = QFileDialog.getOpenFileNames(self, tr('Choose photos of your documents'), start,
                                                tr('Pictures') + ' (*.jpg *.jpeg *.png *.webp *.heic *.heif *.bmp *.tif *.tiff)')
        if paths:
            self.settings.setValue('scan/last_folder', str(Path(paths[0]).parent))
            self.add_paths(paths)

    def _from_phone(self):
        from phone_transfer import PhoneDialog
        dialog = PhoneDialog(self, purpose='scan')
        dialog.exec()
        received = [p for p in dialog.received_paths() if p.lower().endswith(IMAGE_EXT)]
        if received:
            self.add_paths(received)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(IMAGE_EXT) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add_paths([u.toLocalFile() for u in e.mimeData().urls()])
        e.acceptProposedAction()

    def _sync_buttons(self):
        has = 0 <= self.current < len(self.pages)
        for b in (self.btn_auto, self.btn_full, self.btn_left, self.btn_right, self.btn_del, self.btn_fliph,
                  self.btn_flipv, self.btn_dup, self.btn_retake):
            b.setEnabled(has)
        self.save.setEnabled(bool(self.pages))
        n = len(self.pages)
        self.page_label.setText(tr('Page {i} of {n}', i=self.current + 1, n=n) if has else '')
        waiting = len(self._pending)
        kind = self.output.currentData() if hasattr(self, 'output') else 'pdf'
        self.summary.setText(tr('Finding the edges… {n} left', n=waiting) if waiting else
                             (tr('{n} page(s) → one PDF', n=n) if kind == 'pdf' and n > 1 else tr('{n} page(s)', n=n))
                             if n else tr('Add photos of your documents to start.'))
        self.save.setText({'pdf': tr('Save as PDF'), 'images': tr('Save the pictures'),
                           'text': tr('Save the text')}.get(kind, tr('Save the scan')) +
                          (f'  ·  {n}' if n > 1 else ''))

    # ------------------------------------------------------------- result
    def _accept(self):
        if not self.pages:
            return
        if self.id_card.isChecked() and self.output.currentData() == 'pdf' and len(self.pages) % 2:
            QMessageBox.information(self, tr('Scan documents'),
                                    tr('ID card layout puts two photos (front and back) on each page. '
                                       'The last page will have one side only.'))
        self.settings.setValue('scan/size', self.size.currentData())
        self.settings.setValue('scan/quality', self.quality.currentData())
        self.settings.setValue('scan/ocr', self.ocr.isChecked())
        self.settings.setValue('scan/straighten', self.straighten.isChecked())
        self.settings.setValue('scan/trim', self.trim.isChecked())
        self.settings.setValue('scan/margin', self.margin.currentData())
        self.accept()

    def options(self):
        return {
            'scan_pages': [{'path': p['path'], 'corners': p['corners'], 'rotation': p['rotation'],
                            'filter': p['filter'], 'adjust': dict(p.get('adjust') or {}),
                            'fine': float(p.get('fine') or 0.0), 'flip_h': bool(p.get('flip_h')),
                            'flip_v': bool(p.get('flip_v')), 'crop': list(p['crop']) if p.get('crop') else None,
                            'marks': list(p.get('marks') or []) if p.get('marks_key') == self._geo_key(p) else []}
                           for p in self.pages],
            'scan_name': self.name.text().strip() or tr('Scan'),
            'page_size': self.size.currentData(),
            'scan_quality': self.quality.currentData(),
            'scan_ocr': self.ocr.isChecked() and self.output.currentData() == 'pdf',
            'id_card': self.id_card.isChecked() and self.output.currentData() == 'pdf',
            'scan_output': self.output.currentData(),
            'scan_straighten': self.straighten.isChecked(),
            'scan_trim': self.trim.isChecked(),
            'scan_margin': self.margin.currentData(),
        }
