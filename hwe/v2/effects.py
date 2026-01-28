import math
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor, QLinearGradient, QBrush, QPen


def draw_glitch(p: QPainter, w: int, h: int, phase: float) -> None:
    # Background gradient (dark blue-gray)
    grad = QLinearGradient(0, 0, 0, h)
    grad.setColorAt(0.0, QColor(12, 16, 24))
    grad.setColorAt(0.5, QColor(90, 94, 104))
    grad.setColorAt(1.0, QColor(14, 36, 64))
    p.fillRect(0, 0, w, h, QBrush(grad))

    # Scanlines
    p.setPen(QPen(QColor(220, 220, 230, 18), 1))
    for y in range(0, h, 3):
        p.drawLine(0, y, w, y)

    # Glitch bands
    bands = 6
    band_min, band_max = 10, 32
    shift_amp = 12
    col_step, col_w, col_alpha = 180, 10, 50
    band_alpha = 42
    for i in range(bands):
        t = (phase + i * 0.13) % 1.0
        band_h = int(band_min + (band_max - band_min) * (0.5 + 0.5 * abs(math.sin(t * math.pi * 2))))
        yb = int(t * h)
        shift = int(shift_amp * math.sin((phase * 6 + i) * 2))
        p.fillRect(max(0, 0 + shift), yb, max(0, w - abs(shift)), band_h, QColor(180, 190, 210, band_alpha))

        step = max(col_step, w // 8)
        for j in range(0, w, step):
            cx = j + int((math.sin(phase * 24 + j * 0.005 + i) * 0.5 + 0.5) * 30)
            p.fillRect(cx, yb, col_w, band_h, QColor(120, 140, 180, col_alpha))

    # Neon diagonal lines
    neon_color = QColor(64, 160, 255, 140)
    p.setPen(QPen(neon_color, 2))
    for i in range(12):
        offset = int((phase * 140 + i * 60) % (w + h))
        p.drawLine(0, offset, offset, 0)
        p.drawLine(w - offset, h, w, h - offset)

    # Vertical streaks
    p.setPen(QPen(QColor(200, 200, 210, 22), 1))
    for x in range(0, w, max(60, w // 24)):
        jitter = int(5 * math.sin(phase * 10 + x * 0.02))
        p.drawLine(x + jitter, 0, x + jitter, h)


def draw_neon_grid(p: QPainter, w: int, h: int, phase: float) -> None:
    # Dark steel background
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0.0, QColor(18, 22, 30))
    grad.setColorAt(1.0, QColor(8, 10, 14))
    p.fillRect(0, 0, w, h, QBrush(grad))

    # Soft glow matrix
    def glow_circle(cx: int, cy: int, r: int, color: QColor, alpha: int):
        p.setBrush(QColor(color.red(), color.green(), color.blue(), alpha))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - r, cy - r, r * 2, r * 2)

    # Animated neon grid
    p.setPen(QPen(QColor(64, 160, 255, 180), 1))
    spacing = max(40, min(80, w // 24))
    drift = int(10 * math.sin(phase * 2))
    for x in range(0, w, spacing):
        p.drawLine(x + drift, 0, x + drift, h)
    for y in range(0, h, spacing):
        p.drawLine(0, y - drift, w, y - drift)

    # Moving diagonal neon beams
    p.setPen(QPen(QColor(0, 255, 200, 160), 2))
    for i in range(8):
        off = int((phase * 120 + i * 100) % (w + h))
        p.drawLine(0, off // 2, off, 0)
        p.drawLine(w - off, h, w, h - off // 2)

    # Subtle scanlines for texture
    p.setPen(QPen(QColor(200, 220, 240, 18), 1))
    for y in range(0, h, 3):
        p.drawLine(0, y, w, y)


def draw_neon_flux(p: QPainter, w: int, h: int, phase: float) -> None:
    """Chaotic, colorful neon grid with jitter, beams, pulses, and shimmer."""
    # Multi-color diagonal gradient background with time drift
    bg = QLinearGradient(0, 0, w, h)
    t = (math.sin(phase * 2 * math.pi) * 0.5 + 0.5)
    bg.setColorAt(0.0, QColor(20 + int(30 * t), 24, 36))
    bg.setColorAt(0.5, QColor(24, 18 + int(28 * (1 - t)), 44))
    bg.setColorAt(1.0, QColor(12, 16, 26 + int(24 * t)))
    p.fillRect(0, 0, w, h, QBrush(bg))

    # Color palette for neon strokes
    palette = [
        QColor(64, 160, 255, 190),  # cyan
        QColor(0, 255, 200, 190),   # teal
        QColor(255, 80, 200, 190),  # magenta
        QColor(255, 190, 70, 190),  # amber
        QColor(120, 255, 120, 190), # lime
        QColor(180, 120, 255, 190), # violet
    ]

    # Chaotic grid: varying spacing and jitter
    base_spacing = max(36, min(72, w // 24))
    drift_x = int(12 * math.sin(phase * 3.0))
    drift_y = int(12 * math.cos(phase * 2.6))

    # Vertical lines with jitter and color cycling
    for i, x in enumerate(range(0, w, base_spacing)):
        jitter = int(10 * math.sin(phase * 12 + x * 0.01))
        col = palette[(i + int(phase * 20)) % len(palette)]
        p.setPen(QPen(col, 1))
        p.drawLine(x + drift_x + jitter, 0, x + drift_x + jitter, h)

    # Horizontal lines with inverse jitter
    for j, y in enumerate(range(0, h, base_spacing)):
        jitter = int(10 * math.cos(phase * 12 + y * 0.01))
        col = palette[(j + int(phase * 18)) % len(palette)]
        p.setPen(QPen(col, 1))
        p.drawLine(0, y + drift_y + jitter, w, y + drift_y + jitter)

    # Moving neon beams (diagonals) with randomized offsets
    p.setPen(QPen(QColor(255, 255, 255, 160), 2))
    for k in range(10):
        off = int((phase * 140 + k * 80) % (w + h))
        bias = int(40 * math.sin(phase * (k + 1)))
        p.drawLine(0, off // 2 + bias, off, 0)
        p.drawLine(w - off, h, w, h - off // 2 - bias)

    # Pulses: glowing circles emerging at deterministic positions
    p.setPen(Qt.NoPen)
    for idx in range(8):
        seed = idx * 997
        cx = (seed * 13 + int(phase * 600)) % w
        cy = (seed * 29 + int(phase * 500)) % h
        color = palette[(idx + int(phase * 10)) % len(palette)]
        radius = 20 + int(16 * (0.5 + 0.5 * math.sin(phase * 8 + idx)))
        for r, alpha in ((radius, 90), (radius // 2, 160)):
            p.setBrush(QColor(color.red(), color.green(), color.blue(), alpha))
            p.drawEllipse(cx - r, cy - r, r * 2, r * 2)

    # Shimmer points sprinkled across the canvas
    p.setPen(QPen(QColor(220, 240, 255, 170), 1))
    step = max(24, base_spacing)
    for sx in range(0, w, step):
        for sy in range(0, h, step):
            twinkle = int(5 * (1 + math.sin(phase * 18 + sx * 0.02 + sy * 0.02)))
            p.drawLine(sx, sy, sx + twinkle, sy)
            p.drawLine(sx, sy, sx, sy + twinkle)

    # Subtle scanlines and column glitches for texture
    p.setPen(QPen(QColor(200, 220, 240, 18), 1))
    for y in range(0, h, 3):
        p.drawLine(0, y, w, y)
    p.setPen(QPen(QColor(120, 140, 180, 40), 1))
    for x in range(0, w, max(120, w // 10)):
        cx = x + int(20 * math.sin(phase * 24 + x * 0.005))
        p.drawLine(cx, 0, cx, h)


# Lightweight, optimized variant without circles: flux2
_flux2_cache: dict[str, object] = {
    "w": 0,
    "h": 0,
    "x_lines": [],
    "y_lines": [],
    "scanlines": [],
    "shimmer_points": [],
}


def _ensure_flux2_cache(w: int, h: int, spacing: int) -> None:
    global _flux2_cache
    if _flux2_cache["w"] == w and _flux2_cache["h"] == h and _flux2_cache.get("spacing") == spacing:
        return

    # Precompute grid lines and shimmer points to reduce per-frame work
    x_lines = list(range(0, w, spacing))
    y_lines = list(range(0, h, spacing))
    # Scanlines every 4px for cheaper texture
    scanlines = list(range(0, h, 4))
    # Shimmer points coarser than grid to reduce draw calls
    sh_step = max(spacing, 64)
    shimmer_points = [(sx, sy) for sx in range(0, w, sh_step) for sy in range(0, h, sh_step)]

    _flux2_cache["w"] = w
    _flux2_cache["h"] = h
    _flux2_cache["spacing"] = spacing
    _flux2_cache["x_lines"] = x_lines
    _flux2_cache["y_lines"] = y_lines
    _flux2_cache["scanlines"] = scanlines
    _flux2_cache["shimmer_points"] = shimmer_points


def draw_neon_flux2(p: QPainter, w: int, h: int, phase: float) -> None:
    """Chaotic neon grid (optimized): no circles, fewer calls, cached geometry."""
    # Background gradient (static hues with mild drift)
    bg = QLinearGradient(0, 0, w, h)
    t = (math.sin(phase * 2 * math.pi) * 0.5 + 0.5)
    bg.setColorAt(0.0, QColor(22 + int(20 * t), 24, 34))
    bg.setColorAt(0.5, QColor(16, 18 + int(16 * (1 - t)), 40))
    bg.setColorAt(1.0, QColor(12, 14, 28))
    p.fillRect(0, 0, w, h, QBrush(bg))

    # Palette (fewer variants to reduce pen switches)
    palette = (
        QColor(64, 160, 255, 180),   # cyan
        QColor(0, 255, 200, 170),    # teal
        QColor(255, 90, 210, 170),   # magenta
        QColor(255, 190, 70, 160),   # amber
    )

    # Coarser spacing for fewer elements
    spacing = max(56, min(96, w // 18))
    _ensure_flux2_cache(w, h, spacing)
    x_lines = _flux2_cache["x_lines"]  # type: ignore[assignment]
    y_lines = _flux2_cache["y_lines"]  # type: ignore[assignment]
    scanlines = _flux2_cache["scanlines"]  # type: ignore[assignment]
    shimmer_points = _flux2_cache["shimmer_points"]  # type: ignore[assignment]

    # Mild drift and jitter (integer math where possible)
    drift_x = int(8 * math.sin(phase * 2.2))
    drift_y = int(8 * math.cos(phase * 2.0))
    jit_amp = 6

    # Vertical lines
    for i, x in enumerate(x_lines):
        jitter = int(jit_amp * math.sin(phase * 10 + (x * 0.01)))
        col = palette[(i + int(phase * 16)) % len(palette)]
        p.setPen(QPen(col, 1))
        xp = x + drift_x + jitter
        p.drawLine(xp, 0, xp, h)

    # Horizontal lines
    for j, y in enumerate(y_lines):
        jitter = int(jit_amp * math.cos(phase * 10 + (y * 0.01)))
        col = palette[(j + int(phase * 14)) % len(palette)]
        p.setPen(QPen(col, 1))
        yp = y + drift_y + jitter
        p.drawLine(0, yp, w, yp)

    # Fewer beams (diagonals) with deterministic offsets
    p.setPen(QPen(QColor(220, 240, 255, 150), 2))
    for k in range(6):
        off = int((phase * 120 + k * 140) % (w + h))
        bias = int(28 * math.sin(phase * (k + 1)))
        p.drawLine(0, (off // 2) + bias, off, 0)
        p.drawLine(w - off, h, w, h - (off // 2) - bias)

    # Shimmer: draw only a subset per frame to cut work
    p.setPen(QPen(QColor(220, 240, 255, 160), 1))
    select_mod = 5
    phase_bucket = int(phase * 10)
    for idx, (sx, sy) in enumerate(shimmer_points):
        if (idx + phase_bucket) % select_mod != 0:
            continue
        tw = 4 + (idx % 3)  # small, fixed twinkle length
        p.drawLine(sx, sy, sx + tw, sy)
        p.drawLine(sx, sy, sx, sy + tw)

    # Subtle scanlines for texture (precomputed)
    p.setPen(QPen(QColor(200, 220, 240, 16), 1))
    for y in scanlines:
        p.drawLine(0, y, w, y)


# Flux3: more dynamic, no circles, higher-contrast background and unique motion
_flux3_cache: dict[str, object] = {
    "w": 0,
    "h": 0,
    "spacing": 0,
    "x_lines": [],
    "y_lines": [],
    "scanlines": [],
    "block_points": [],
}


def _ensure_flux3_cache(w: int, h: int, spacing: int) -> None:
    global _flux3_cache
    if (
        _flux3_cache["w"] == w
        and _flux3_cache["h"] == h
        and _flux3_cache["spacing"] == spacing
    ):
        return

    x_lines = list(range(0, w, spacing))
    y_lines = list(range(0, h, spacing))
    scanlines = list(range(0, h, 4))
    # Sparse block flickers for uniqueness; coarser sampling to reduce work
    blk_step_x = max(spacing * 2, 120)
    blk_step_y = max(spacing * 2, 120)
    block_points = [(x, y) for x in range(0, w, blk_step_x) for y in range(0, h, blk_step_y)]

    _flux3_cache["w"] = w
    _flux3_cache["h"] = h
    _flux3_cache["spacing"] = spacing
    _flux3_cache["x_lines"] = x_lines
    _flux3_cache["y_lines"] = y_lines
    _flux3_cache["scanlines"] = scanlines
    _flux3_cache["block_points"] = block_points


def draw_neon_flux3(p: QPainter, w: int, h: int, phase: float) -> None:
    """High-contrast, dynamic neon without circles; unique motion and color chase."""
    # Multi-stop, high-contrast gradient with dynamic tint
    bg = QLinearGradient(0, 0, w, h)
    t = (math.sin(phase * 2.2 * math.pi) * 0.5 + 0.5)
    # Base stops (deep navy -> indigo -> cyan -> fuchsia -> amber -> emerald -> graphite)
    stops = [
        (0.0, QColor(16 + int(18 * t), 18, 30)),    # deep navy
        (0.16, QColor(40, 28 + int(20 * (1 - t)), 80)),  # indigo
        (0.33, QColor(28, 100 + int(40 * t), 170)),      # cyan
        (0.50, QColor(170, 50 + int(30 * t), 120)),      # fuchsia
        (0.66, QColor(220, 140 + int(30 * (1 - t)), 40)),# amber
        (0.83, QColor(40, 180, 100 + int(20 * t))),      # emerald
        (1.0, QColor(18, 28 + int(12 * t), 38)),         # graphite
    ]
    for pos, col in stops:
        bg.setColorAt(pos, col)
    p.fillRect(0, 0, w, h, QBrush(bg))

    # Coarser spacing for fewer elements but more motion
    spacing = max(52, min(90, w // 20))
    _ensure_flux3_cache(w, h, spacing)
    x_lines = _flux3_cache["x_lines"]  # type: ignore[assignment]
    y_lines = _flux3_cache["y_lines"]  # type: ignore[assignment]
    scanlines = _flux3_cache["scanlines"]  # type: ignore[assignment]
    block_points = _flux3_cache["block_points"]  # type: ignore[assignment]

    # High-contrast palette for lines and ribbons
    palette = (
        QColor(64, 200, 255, 190),   # bright cyan
        QColor(255, 88, 220, 190),   # vivid magenta
        QColor(255, 220, 80, 190),   # electric amber
        QColor(120, 255, 120, 190),  # lime
        QColor(180, 120, 255, 190),  # violet
        QColor(0, 255, 200, 190),    # teal
    )

    # Dynamic warp and jitter
    drift_x = int(14 * math.sin(phase * 2.6))
    drift_y = int(14 * math.cos(phase * 2.2))
    jit_amp = 7

    # Vertical lines with wave warp and color chase
    for i, x in enumerate(x_lines):
        jitter = int(jit_amp * math.sin(phase * 12 + (x * 0.01)))
        col = palette[(i + int(phase * 20)) % len(palette)]
        p.setPen(QPen(col, 1))
        xp = x + drift_x + jitter
        p.drawLine(xp, 0, xp, h)

    # Horizontal lines with inverse warp
    for j, y in enumerate(y_lines):
        jitter = int(jit_amp * math.cos(phase * 12 + (y * 0.01)))
        col = palette[(j + int(phase * 18)) % len(palette)]
        p.setPen(QPen(col, 1))
        yp = y + drift_y + jitter
        p.drawLine(0, yp, w, yp)

    # Ribbons: diagonal strokes with modulated thickness and high contrast
    for k in range(7):
        col = palette[(k + int(phase * 12)) % len(palette)]
        width = 2 + int(2 * (0.5 + 0.5 * abs(math.sin(phase * 5 + k))))
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 160), width))
        off = int((phase * 180 + k * 160) % (w + h))
        bias = int(32 * math.sin(phase * (k + 1)))
        p.drawLine(0, (off // 2) + bias, off, 0)
        p.drawLine(w - off, h, w, h - (off // 2) - bias)

    # Color-chase segments along a subset of vertical lines (unique motion)
    seg_len = 28
    p.setPen(QPen(QColor(255, 255, 255, 180), 2))
    for idx, x in enumerate(x_lines[::3]):  # every 3rd line
        base = int((phase * 600 + idx * 50) % h)
        p.drawLine(x, max(0, base - seg_len), x, base)
        p.drawLine(x, min(h, base + seg_len), x, min(h, base + seg_len * 2))

    # Sparse block flickers at coarse intersections (no circles)
    for bi, (bx, by) in enumerate(block_points):
        # Alternate selection to cut workload
        if (bi + int(phase * 10)) % 3 != 0:
            continue
        col = palette[(bi + int(phase * 8)) % len(palette)]
        p.fillRect(bx, by, 6, 2, QColor(col.red(), col.green(), col.blue(), 150))
        p.fillRect(bx + 10, by + 6, 4, 2, QColor(col.red(), col.green(), col.blue(), 130))

    # Subtle scanlines for texture (precomputed)
    p.setPen(QPen(QColor(200, 220, 240, 16), 1))
    for y in scanlines:
        p.drawLine(0, y, w, y)