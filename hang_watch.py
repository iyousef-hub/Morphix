"""Writes the interface thread's stack to the log when the window stops answering.

A timer on the interface thread updates a heartbeat. A background thread checks it:
if the heartbeat is older than `limit` seconds, it dumps every thread's Python stack
once per freeze. The text lands in the log (Windows: %LOCALAPPDATA%\\Morphix\\logs)
so a "Not responding" report can be traced to the exact call that blocked.
"""
import faulthandler
import sys
import threading
import time

from PySide6.QtCore import QTimer


def start(app, limit=5.0):
    state = {'beat': time.monotonic(), 'reported': False}

    def beat():
        state['beat'] = time.monotonic()
        state['reported'] = False

    timer = QTimer(app)
    timer.setInterval(500)
    timer.timeout.connect(beat)
    timer.start()

    def watch():
        while True:
            time.sleep(1.0)
            if time.monotonic() - state['beat'] > limit and not state['reported']:
                state['reported'] = True
                try:
                    stream = sys.stderr or sys.stdout
                    if stream is None:
                        continue
                    stream.write(f'\n[Morphix] The window has not answered for {limit:.0f}s. Stacks:\n')
                    stream.flush()
                    faulthandler.dump_traceback(file=stream, all_threads=True)
                    stream.flush()
                except Exception:
                    pass

    threading.Thread(target=watch, name='morphix-hang-watch', daemon=True).start()
    app._hang_timer = timer
    return timer
