"""Run slow helpers (FFmpeg probes, thumbnails) off the interface thread.

Anything that waits on an external program must never run in a Qt slot: the
window stops answering and Windows labels it "Not responding".  `run_async`
runs `fn` in a pool thread and calls `done(result)` back on the GUI thread
(only if the receiver is still alive).
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Bridge(QObject):
    finished = Signal(object, object)


class _Task(QRunnable):
    def __init__(self, fn, bridge):
        super().__init__()
        self.fn, self.bridge = fn, bridge
        self.setAutoDelete(True)

    def run(self):
        try:
            result, error = self.fn(), None
        except Exception as exc:          # never let a worker thread crash the app
            result, error = None, exc
        try:
            self.bridge.finished.emit(result, error)
        except RuntimeError:              # receiver already deleted
            pass


_pool = None


def _get_pool():
    global _pool
    if _pool is None:
        _pool = QThreadPool()
        _pool.setMaxThreadCount(2)
    return _pool


def run_async(owner: QObject, fn, done):
    """Run fn() in the background; done(result, error) runs on the GUI thread."""
    bridge = _Bridge(owner)
    bridge.finished.connect(lambda result, error: (done(result, error), bridge.deleteLater()))
    _get_pool().start(_Task(fn, bridge))
    return bridge
