import sys
import ctypes
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPainter
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from win import attach_to_workerw, is_occluded
from effects import draw_glitch, draw_neon_grid, draw_neon_flux, draw_neon_flux2, draw_neon_flux3


class DynamicWallpaper(QOpenGLWidget):
    def __init__(self, effect: str = "glitch"):
        super().__init__()

        self.effect = effect

        self.setWindowFlags(
            Qt.Window | Qt.FramelessWindowHint | Qt.Tool | Qt.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        screen = QApplication.primaryScreen()
        size = screen.size()
        self.resize(size.width(), size.height())
        self.move(0, 0)

        self.phase = 0.0
        self.frame_interval_ms = int(1000 / 30)
        self.frame_count_total = 0
        self.frame_count_second = 0
        self._last_fps_print_ms = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(self.frame_interval_ms)

        self.visibility_timer = QTimer(self)
        self.visibility_timer.timeout.connect(self._check_visibility)
        self.visibility_timer.start(800)

    def _tick(self):
        self.phase = (self.phase + 0.0035) % 1.0
        self.update()

        self.frame_count_total += 1
        self.frame_count_second += 1
        now_ms = ctypes.windll.kernel32.GetTickCount64()
        if self._last_fps_print_ms == 0:
            self._last_fps_print_ms = now_ms
        elif now_ms - self._last_fps_print_ms >= 1000:
            print(f"FPS: {self.frame_count_second}, Total Frames: {self.frame_count_total}")
            self.frame_count_second = 0
            self._last_fps_print_ms = now_ms

    def paintGL(self):
        painter = QPainter(self)
        try:
            # Disable antialiasing for flux2/flux3 to reduce CPU; keep for others
            if self.effect in ("flux2", "flux3"):
                painter.setRenderHint(QPainter.Antialiasing, False)
            else:
                painter.setRenderHint(QPainter.Antialiasing, True)
            w, h = self.width(), self.height()

            if self.effect == "neon":
                draw_neon_grid(painter, w, h, self.phase)
            elif self.effect == "flux":
                draw_neon_flux(painter, w, h, self.phase)
            elif self.effect == "flux2":
                draw_neon_flux2(painter, w, h, self.phase)
            elif self.effect == "flux3":
                draw_neon_flux3(painter, w, h, self.phase)
            else:
                draw_glitch(painter, w, h, self.phase)

            print("frame gen", self.frame_count_total)
        finally:
            painter.end()

    def _check_visibility(self):
        my_hwnd = int(self.winId())
        occluded = is_occluded(my_hwnd, use_work_area=True, tolerance=4)
        if occluded:
            if self.timer.isActive():
                print("Desktop occluded: pause animation")
                self.timer.stop()
        else:
            if not self.timer.isActive():
                print("Desktop visible: resume animation")
                self.timer.start(self.frame_interval_ms)


def main():
    effect = "glitch"
    for i, arg in enumerate(sys.argv):
        if arg == "--effect" and i + 1 < len(sys.argv):
            effect = sys.argv[i + 1].strip().lower()

    app = QApplication(sys.argv)
    wall = DynamicWallpaper(effect=effect)
    wall.show()

    attached = attach_to_workerw(int(wall.winId()))
    if not attached:
        print("[WARN] Не вдалося прив’язати до WorkerW. Показую у повноекранному режимі.")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()