import sys
import os
import json
import ctypes
import math
from pathlib import Path
from ctypes import wintypes
from typing import Optional
try:
    import yaml  # type: ignore
    _HAS_YAML = True
except Exception:
    _HAS_YAML = False

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QBrush, QImage, QPixmap, QPen, QFont, QFontMetrics
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtOpenGLWidgets import QOpenGLWidget


# --- Windows interop (ctypes) -------------------------------------------------
user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi

DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _is_window_cloaked(hwnd: int) -> bool:
    val = ctypes.c_int(0)
    res = dwmapi.DwmGetWindowAttribute(
        ctypes.c_void_p(hwnd), DWMWA_CLOAKED, ctypes.byref(val), ctypes.sizeof(val)
    )
    return res == 0 and val.value != 0


def _get_window_bounds(hwnd: int) -> wintypes.RECT:
    rect = wintypes.RECT()
    res = dwmapi.DwmGetWindowAttribute(
        ctypes.c_void_p(hwnd),
        DWMWA_EXTENDED_FRAME_BOUNDS,
        ctypes.byref(rect),
        ctypes.sizeof(rect),
    )
    if res != 0:
        user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect))
    return rect


def _get_monitor_rects(hwnd: int) -> tuple[wintypes.RECT, wintypes.RECT]:
    MONITOR_DEFAULTTONEAREST = 2
    hmon = user32.MonitorFromWindow(ctypes.c_void_p(hwnd), MONITOR_DEFAULTTONEAREST)
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
        return info.rcMonitor, info.rcWork
    # Fallback: primary screen via system metrics
    mon = wintypes.RECT()
    mon.left = 0
    mon.top = 0
    mon.right = user32.GetSystemMetrics(0)
    mon.bottom = user32.GetSystemMetrics(1)
    return mon, mon

# --- Render configuration ------------------------------------------------------
FPS = 30
RENDER_MODE = "live"  # "prerender" | "live"
# Якщо попередньо рендеримо кадри, баланс пам'ять/якість
FRAME_COUNT = 90           # ~3 секунди при 30 FPS у циклі
SCALE_FACTOR = 0.4         # масштаб при генерації кадрів (менше — менше пам’яті)
SCALING_QUALITY = Qt.FastTransformation  # швидше за рахунок якості при масштабуванні

# --- Config loading -----------------------------------------------------------
DEFAULT_CONFIG = {
    "fps": FPS,
    "render_mode": RENDER_MODE,
    "frame_count": FRAME_COUNT,
    "scale_factor": SCALE_FACTOR,
    "scaling_quality": "fast",  # fast | smooth
    "effect": "glitch",  # glitch | matrix | matrix_text
    "animation": {
        "gradient_top": "#0c1018",
        "gradient_mid": "#5a5e68",
        "gradient_bottom": "#0e2440",
        "scanlines_step": 3,
        "scanlines_alpha": 18,
        "glitch_bands": 6,
        "glitch_shift_amp": 12,
        "glitch_band_min": 10,
        "glitch_band_max": 30,
        "glitch_columns_step": 180,
        "glitch_column_width": 10,
        "glitch_column_alpha": 50,
        "glitch_band_alpha": 40,
        "neon_lines": 12,
        "neon_color": "#40a0ff",
        "neon_alpha": 140,
        "vertical_streak_step": 60,
        "vertical_streak_alpha": 22,
    },
    "matrix": {
        "columns_step": 18,
        "trail_length": 14,
        "speed_min": 90,   # px/sec
        "speed_max": 220,  # px/sec
        "head_color": "#00ff88",
        "trail_color": "#00ff44",
        "background_dim_alpha": 20,
    },
    "matrix_text": {
        "columns_step": 18,
        "font_size": 16,
        "font_family": "Consolas",
        "bold": False,
        "trail_length": 14,
        "speed_min": 90,
        "speed_max": 220,
        "head_color": "#00ff88",
        "trail_color": "#00ff44",
        "background_dim_alpha": 24,
        "glyphs": "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "glyph_change_rate": 25
    },
    "occlusion": {
        "check_work_area": True,
        "tolerance": 4,
        "pause_on_occlude": True,
    },
}


def _parse_color(val):
    if isinstance(val, str):
        v = val.lstrip('#')
        if len(v) in (6, 8):
            r = int(v[0:2], 16)
            g = int(v[2:4], 16)
            b = int(v[4:6], 16)
            a = int(v[6:8], 16) if len(v) == 8 else 255
            return QColor(r, g, b, a)
    if isinstance(val, (list, tuple)) and len(val) in (3, 4):
        r, g, b = val[0], val[1], val[2]
        a = val[3] if len(val) == 4 else 255
        return QColor(int(r), int(g), int(b), int(a))
    return QColor(255, 255, 255)


def load_config() -> dict:
    # Allow override via CLI: --config <path> or env HWE_CONFIG
    cfg_path = None
    for i, arg in enumerate(sys.argv):
        if arg == "--config" and i + 1 < len(sys.argv):
            cfg_path = Path(sys.argv[i + 1])
            break
    if cfg_path is None:
        env_path = os.environ.get("HWE_CONFIG")
        if env_path:
            cfg_path = Path(env_path)

    candidates = [
        cfg_path if cfg_path else Path("config.json"),
        Path("config.yaml"),
        Path("config.yml"),
    ]

    for p in candidates:
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    if p.suffix.lower() == ".json":
                        return json.load(f) or {}
                    else:
                        if _HAS_YAML:
                            return yaml.safe_load(f) or {}
                        else:
                            print(f"[WARN] YAML config {p.name} знайдено, але PyYAML не встановлено. Використовую дефолт.")
            except Exception as e:
                print(f"[WARN] Не вдалося прочитати конфіг {p.name}: {e}")
                break
    return DEFAULT_CONFIG.copy()


CONFIG = load_config()
ANIM_CFG = CONFIG.get("animation", DEFAULT_CONFIG["animation"]).copy()
OCCLUSION_CFG = CONFIG.get("occlusion", DEFAULT_CONFIG["occlusion"]).copy()
MATRIX_CFG = CONFIG.get("matrix", DEFAULT_CONFIG["matrix"]).copy()
MATRIX_TEXT_CFG = CONFIG.get("matrix_text", DEFAULT_CONFIG["matrix_text"]).copy()
EFFECT = str(CONFIG.get("effect", DEFAULT_CONFIG["effect"]))

FPS = int(CONFIG.get("fps", FPS))
RENDER_MODE = str(CONFIG.get("render_mode", RENDER_MODE))
FRAME_COUNT = int(CONFIG.get("frame_count", FRAME_COUNT))
SCALE_FACTOR = float(CONFIG.get("scale_factor", SCALE_FACTOR))
SCALING_QUALITY = (
    Qt.SmoothTransformation if str(CONFIG.get("scaling_quality", "fast")).lower() == "smooth" else Qt.FastTransformation
)


def _draw_matrix_rain(painter: QPainter, w: int, h: int, t_seconds: float) -> None:
    # Background slight dim
    dim_alpha = int(MATRIX_CFG.get("background_dim_alpha", 20))
    painter.fillRect(0, 0, w, h, QColor(0, 0, 0, dim_alpha))

    step = int(MATRIX_CFG.get("columns_step", 18))
    trail_len = int(MATRIX_CFG.get("trail_length", 14))
    vmin = float(MATRIX_CFG.get("speed_min", 90.0))
    vmax = float(MATRIX_CFG.get("speed_max", 220.0))
    head_col = _parse_color(MATRIX_CFG.get("head_color", "#00ff88"))
    trail_col_base = _parse_color(MATRIX_CFG.get("trail_color", "#00ff44"))

    # Deterministic pseudo-random by column X using a simple hash
    def _col_rng(x: int) -> float:
        return ((x * 1103515245 + 12345) & 0xFFFFFFFF) / 0xFFFFFFFF

    for x in range(0, w, step):
        r = _col_rng(x)
        speed = vmin + (vmax - vmin) * r  # px/sec
        phase = (t_seconds * speed + (r * h * 0.5)) % h
        head_y = int(phase)

        # Draw head (bright)
        painter.fillRect(x, head_y, step - 2, step, head_col)

        # Trail below head
        for i in range(1, trail_len + 1):
            yy = head_y - i * step
            if yy < -step:
                break
            # Alpha falls off quadratically
            a = max(0, 200 - int((i / trail_len) ** 2 * 200))
            col = QColor(trail_col_base.red(), trail_col_base.green(), trail_col_base.blue(), a)
            painter.fillRect(x, yy, step - 2, step, col)

        # Occasional flicker blocks above
        if int(t_seconds * 10 + x) % 12 == 0:
            flick_y = (head_y + step * 2) % h
            painter.fillRect(x, flick_y, step - 2, step, QColor(0, 255, 90, 60))


def _draw_matrix_text(painter: QPainter, w: int, h: int, t_seconds: float) -> None:
    # Background dim for contrast
    dim_alpha = int(MATRIX_TEXT_CFG.get("background_dim_alpha", 24))
    painter.fillRect(0, 0, w, h, QColor(0, 0, 0, dim_alpha))

    # Font setup
    font_size = int(MATRIX_TEXT_CFG.get("font_size", 16))
    font_family = str(MATRIX_TEXT_CFG.get("font_family", "Consolas"))
    bold = bool(MATRIX_TEXT_CFG.get("bold", False))
    font = QFont(font_family, font_size)
    font.setBold(bold)
    painter.setFont(font)
    fm: QFontMetrics = painter.fontMetrics()

    # Geometry and params
    col_step_cfg = int(MATRIX_TEXT_CFG.get("columns_step", 18))
    step_x = max(12, min(col_step_cfg, max(12, fm.averageCharWidth())))
    step_y = fm.height()

    trail_len = int(MATRIX_TEXT_CFG.get("trail_length", 14))
    vmin = float(MATRIX_TEXT_CFG.get("speed_min", 90.0))
    vmax = float(MATRIX_TEXT_CFG.get("speed_max", 220.0))
    head_col = _parse_color(MATRIX_TEXT_CFG.get("head_color", "#00ff88"))
    trail_col_base = _parse_color(MATRIX_TEXT_CFG.get("trail_color", "#00ff44"))
    glyphs = str(MATRIX_TEXT_CFG.get("glyphs", "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    change_rate = int(MATRIX_TEXT_CFG.get("glyph_change_rate", 25))  # changes/sec

    def _col_rng(x: int) -> float:
        return ((x * 1103515245 + 12345) & 0xFFFFFFFF) / 0xFFFFFFFF

    time_bucket = int(t_seconds * max(1, change_rate))

    for x in range(0, w, step_x):
        r = _col_rng(x)
        speed = vmin + (vmax - vmin) * r
        phase = (t_seconds * speed + (r * h * 0.5)) % h
        head_y = int(phase)

        # Draw head character
        painter.setPen(head_col)
        head_hash = (x * 911 + head_y * 3571 + time_bucket * 131071) & 0xFFFFFFFF
        ch = glyphs[head_hash % max(1, len(glyphs))]
        painter.drawText(x, head_y + fm.ascent(), ch)

        # Trail below head
        for i in range(1, trail_len + 1):
            yy = head_y - i * step_y
            if yy < -step_y:
                break
            a = max(0, 220 - int((i / trail_len) ** 2 * 220))
            col = QColor(trail_col_base.red(), trail_col_base.green(), trail_col_base.blue(), a)
            painter.setPen(col)
            hsh = (x * 911 + yy * 3571 + time_bucket * 131071 + i * 17) & 0xFFFFFFFF
            ch2 = glyphs[hsh % max(1, len(glyphs))]
            painter.drawText(x, yy + fm.ascent(), ch2)


def _draw_futuristic(painter: QPainter, w: int, h: int, phase: float) -> None:
    """Малює футуристичний фон на базі параметрів із конфігу."""

    # Бекграунд: вертикальний градієнт
    grad_top = _parse_color(ANIM_CFG.get("gradient_top"))
    grad_mid = _parse_color(ANIM_CFG.get("gradient_mid"))
    grad_bottom = _parse_color(ANIM_CFG.get("gradient_bottom"))
    grad = QLinearGradient(0, 0, 0, h)
    grad.setColorAt(0.0, grad_top)
    grad.setColorAt(0.5, grad_mid)
    grad.setColorAt(1.0, grad_bottom)
    painter.fillRect(0, 0, w, h, QBrush(grad))

    # Сканлайни
    scan_step = int(ANIM_CFG.get("scanlines_step", 3))
    scan_alpha = int(ANIM_CFG.get("scanlines_alpha", 18))
    painter.setPen(QPen(QColor(255, 255, 255, scan_alpha), 1))
    for y in range(0, h, max(1, scan_step)):
        painter.drawLine(0, y, w, y)

    # Гліч-бенди
    painter.setPen(Qt.NoPen)
    bands = int(ANIM_CFG.get("glitch_bands", 6))
    shift_amp = float(ANIM_CFG.get("glitch_shift_amp", 12))
    band_min = int(ANIM_CFG.get("glitch_band_min", 10))
    band_max = int(ANIM_CFG.get("glitch_band_max", 30))
    col_step = int(ANIM_CFG.get("glitch_columns_step", 180))
    col_w = int(ANIM_CFG.get("glitch_column_width", 10))
    col_alpha = int(ANIM_CFG.get("glitch_column_alpha", 50))
    band_alpha = int(ANIM_CFG.get("glitch_band_alpha", 40))
    for i in range(bands):
        t = (phase + i * 0.13) % 1.0
        band_h = int(band_min + (band_max - band_min) * (0.5 + 0.5 * abs(math.sin(t * math.pi * 2))))
        yb = int(t * h)
        shift = int(shift_amp * math.sin((phase * 6 + i) * 2))
        painter.fillRect(max(0, 0 + shift), yb, max(0, w - abs(shift)), band_h, QColor(180, 190, 210, band_alpha))

        step = max(col_step, w // 8)
        for j in range(0, w, step):
            cx = j + int((math.sin(phase * 24 + j * 0.005 + i) * 0.5 + 0.5) * 30)
            painter.fillRect(cx, yb, col_w, band_h, QColor(120, 140, 180, col_alpha))

    # Вертикальні стріки
    v_step = int(ANIM_CFG.get("vertical_streak_step", 60))
    v_alpha = int(ANIM_CFG.get("vertical_streak_alpha", 22))
    painter.setPen(QPen(QColor(200, 200, 210, v_alpha), 1))
    for x in range(0, w, max(1, min(v_step, max(60, w // 24)))):
        jitter = int(5 * math.sin(phase * 10 + x * 0.02))
        painter.drawLine(x + jitter, 0, x + jitter, h)


def _spawn_workerw() -> None:
    """Ask Windows to spawn a hidden WorkerW behind the desktop icons."""
    progman = user32.FindWindowW("Progman", None)
    if progman:
        result = ctypes.c_ulong()
        # 0x052C – undocumented message used by Wallpaper Engine approach
        user32.SendMessageTimeoutW(progman, 0x052C, 0, 0, 0, 1000, ctypes.byref(result))


def _get_workerw() -> Optional[int]:
    """Locate the WorkerW window handle used for drawing behind desktop icons."""
    _spawn_workerw()

    workerw_holder = ctypes.c_void_p(None)

    # EnumWindows callback signature: BOOL CALLBACK EnumWindowsProc(HWND hwnd, LPARAM lParam)
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _enum_windows(hwnd, lparam):  # type: ignore[override]
        # Find SHELLDLL_DefView under this top-level window
        shell = user32.FindWindowExW(hwnd, 0, "SHELLDLL_DefView", 0)
        if shell:
            # The next WorkerW in Z-order is typically the target we want
            h_workerw = user32.FindWindowExW(0, hwnd, "WorkerW", 0)
            if h_workerw:
                workerw_holder.value = h_workerw
                return False  # stop enumeration
        return True

    user32.EnumWindows(EnumProc(_enum_windows), 0)

    if workerw_holder.value:
        return int(workerw_holder.value)

    # Fallback: just find any WorkerW if the above did not succeed
    fallback = user32.FindWindowExW(0, 0, "WorkerW", 0)
    return int(fallback) if fallback else None


def attach_to_workerw(qt_hwnd: int) -> bool:
    """Reparent the given window handle to WorkerW so it renders as dynamic wallpaper."""
    workerw = _get_workerw()
    if not workerw:
        return False

    # Set parent of our Qt window to the WorkerW
    res = user32.SetParent(ctypes.c_void_p(qt_hwnd), ctypes.c_void_p(workerw))
    return bool(res)


# --- Qt widget with simple animated gradient ---------------------------------
class DynamicWallpaper(QOpenGLWidget):
    def __init__(self):
        super().__init__()

        # Make the window borderless and ignore input (click-through)
        self.setWindowFlags(
            Qt.Window
            | Qt.FramelessWindowHint
            | Qt.Tool  # avoid Alt-Tab
            | Qt.BypassWindowManagerHint
        )
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        # Fullscreen over the primary screen size
        screen = QApplication.primaryScreen()
        size = screen.size()
        self.resize(size.width(), size.height())
        self.move(0, 0)

        # Animation state
        self.phase = 0.0
        self.time_s = 0.0
        self.frame_index = 0
        self.frames: list[QPixmap] = []
        self.frame_interval_ms = int(1000 / FPS)
        self.frame_count_total = 0
        self.frame_count_second = 0
        self._last_fps_print_ms = 0

        # Побудова пайплайну рендеру
        if RENDER_MODE == "prerender":
            self._pre_render_frames()

        # Основний таймер анімації
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(self.frame_interval_ms)

        # Таймер перевірки перекриття робочого столу (паузимо при фулскріні)
        self.visibility_timer = QTimer(self)
        self.visibility_timer.timeout.connect(self._check_visibility)
        self.visibility_timer.start(750)

    def _pre_render_frames(self):
        screen = QApplication.primaryScreen()
        sw = int(screen.size().width() * SCALE_FACTOR)
        sh = int(screen.size().height() * SCALE_FACTOR)

        frames: list[QPixmap] = []
        for i in range(FRAME_COUNT):
            phase = i / FRAME_COUNT
            img = QImage(sw, sh, QImage.Format_RGB32)
            painter = QPainter(img)
            painter.setRenderHint(QPainter.Antialiasing, True)

            if EFFECT == "matrix":
                # t_seconds: approximate seconds for pre-render timeline
                t_seconds = i / max(1, FPS)
                _draw_matrix_rain(painter, sw, sh, t_seconds)
            elif EFFECT == "matrix_text":
                t_seconds = i / max(1, FPS)
                _draw_matrix_text(painter, sw, sh, t_seconds)
            else:
                # Футуристичний рендер
                _draw_futuristic(painter, sw, sh, phase)

            painter.end()
            frames.append(QPixmap.fromImage(img))

        self.frames = frames
        self.frames = [f.scaled(self.size(), Qt.IgnoreAspectRatio, SCALING_QUALITY) for f in self.frames]

    def _tick(self):
        if RENDER_MODE == "prerender" and self.frames:
            self.frame_index = (self.frame_index + 1) % len(self.frames)
        else:
            self.phase = (self.phase + 0.0025) % 1.0
            self.time_s += self.frame_interval_ms / 1000.0
        self.update()
        # Лічильник кадрів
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
            painter.setRenderHint(QPainter.Antialiasing, True)

            w = self.width()
            h = self.height()

            if RENDER_MODE == "prerender" and self.frames:
                # Малюємо заздалегідь згенерований кадр (вже масштабований у _pre_render_frames)
                pix = self.frames[self.frame_index]
                painter.drawPixmap(self.rect(), pix)
            else:
                # Live-рендер: вибір ефекту
                if EFFECT == "matrix":
                    _draw_matrix_rain(painter, w, h, self.time_s)
                elif EFFECT == "matrix_text":
                    _draw_matrix_text(painter, w, h, self.time_s)
                else:
                    _draw_futuristic(painter, w, h, self.phase)

            # Логування кадру
            print("frame gen", self.frame_count_total)
        finally:
            painter.end()

    def _check_visibility(self):
        # Перевіряємо повне перекриття будь-яким топ-левел вікном на моніторі нашого вікна
        occluded = False

        # Геометрія монітора нашого вікна
        my_hwnd = int(self.winId())
        rc_mon, rc_work = _get_monitor_rects(my_hwnd)

        tol = int(OCCLUSION_CFG.get("tolerance", 4))
        use_work = bool(OCCLUSION_CFG.get("check_work_area", True))
        target_rect = rc_work if use_work else rc_mon

        def covers(r1: wintypes.RECT, r2: wintypes.RECT, t: int = tol) -> bool:
            return (
                abs(r1.left - r2.left) <= t
                and abs(r1.top - r2.top) <= t
                and abs(r1.right - r2.right) <= t
                and abs(r1.bottom - r2.bottom) <= t
            )

        # Перебираємо всі топ-левел вікна і шукаємо те, що покриває монітор/робобласть
        def enum_proc(hwnd, lparam):
            nonlocal occluded

            # Ігнор системних: наш WorkerW, Progman
            cls_buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(ctypes.c_void_p(hwnd), cls_buf, 256)
            cls = cls_buf.value
            if cls in ("Progman", "WorkerW"):
                return True

            # Ігнор невидимих/мінімізованих/зачохлених
            if (
                not user32.IsWindowVisible(ctypes.c_void_p(hwnd))
                or user32.IsIconic(ctypes.c_void_p(hwnd))
                or _is_window_cloaked(hwnd)
            ):
                return True

            # Вікно має бути на нашому моніторі
            rc_wmon, _ = _get_monitor_rects(hwnd)
            if not covers(rc_wmon, rc_mon, 100):  # якщо на іншому моніторі — пропускаємо
                return True

            wb = _get_window_bounds(hwnd)
            if covers(wb, target_rect) or bool(user32.IsZoomed(ctypes.c_void_p(hwnd))):
                occluded = True
                return False  # зупинити перебір — достатньо одного перекриваючого вікна

            return True

        EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        user32.EnumWindows(EnumProc(enum_proc), 0)

        # Керуємо таймером анімації та логування
        if occluded:
            if OCCLUSION_CFG.get("pause_on_occlude", True):
                if self.timer.isActive():
                    print("Desktop occluded: pause animation")
                    self.timer.stop()
            else:
                print("Desktop occluded: continue (pause disabled)")
        else:
            if not self.timer.isActive():
                print("Desktop visible: resume animation")
                self.timer.start(self.frame_interval_ms)


def main():
    app = QApplication(sys.argv)

    wall = DynamicWallpaper()
    wall.show()  # must be shown before obtaining a valid native handle

    # Attach to WorkerW (behind desktop icons)
    attached = attach_to_workerw(int(wall.winId()))
    if not attached:
        # If attachment fails, it will still render as a regular fullscreen window
        print("[WARN] Не вдалося прив’язати до WorkerW. Показую у повноекранному режимі.")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()