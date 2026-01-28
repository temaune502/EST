import random
import math
from PySide6.QtGui import QColor, QRadialGradient, QBrush, QLinearGradient, QPen, QFont
from PySide6.QtCore import Qt
from effects import BaseEffect

class BlackHoleEffect(BaseEffect):
    EFFECT_NAME = "black_hole"
    
    def __init__(self):
        super().__init__()
        self.particles = None
        self.stars = None

    def draw(self, p, w, h, phase):
        cx, cy = w // 2, h // 2
        bh_radius = 120  # Base radius of the event horizon
        disk_tilt = 0.25 # Radians

        if self.particles is None:
            self.particles = []
            for _ in range(400):
                self.particles.append({
                    'angle': random.uniform(0, math.pi * 2),
                    'dist': random.uniform(bh_radius * 1.2, w * 0.8),
                    'speed': random.uniform(0.01, 0.03),
                    'size': random.uniform(1, 2.5),
                    'hue': random.uniform(0.05, 0.12)  # Orange/Gold
                })
            
            self.stars = []
            for _ in range(200):
                self.stars.append({
                    'x': random.uniform(0, w),
                    'y': random.uniform(0, h),
                    'size': random.uniform(0.5, 1.5),
                    'alpha': random.randint(100, 255)
                })

        # --- BACKGROUND ---
        bg_grad = QRadialGradient(cx, cy, max(w, h))
        bg_grad.setColorAt(0, QColor(10, 5, 15))
        bg_grad.setColorAt(1, QColor(0, 0, 0))
        if self.show_background:
            p.fillRect(0, 0, w, h, QBrush(bg_grad))

        # --- 1. LENSING BACKGROUND STARS ---
        for star in self.stars:
            dx = star['x'] - cx
            dy = star['y'] - cy
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < 1: dist = 1
            e_radius = bh_radius * 1.5
            distortion = (e_radius * e_radius) / dist
            lx = cx + dx * (1 + distortion / dist)
            ly = cy + dy * (1 + distortion / dist)
            alpha = star['alpha']
            if dist < bh_radius * 1.1:
                alpha = int(alpha * max(0, (dist - bh_radius) / (bh_radius * 0.1)))
            if alpha > 0:
                p.setPen(QColor(255, 255, 255, alpha))
                p.drawPoint(int(lx), int(ly))

        # --- 2. PHOTON SPHERE ---
        glow_r = bh_radius * 1.4 + 15 * math.sin(phase * 3)
        p_grad = QRadialGradient(cx, cy, glow_r)
        p_grad.setColorAt(0.65, QColor(0, 0, 0, 0))
        p_grad.setColorAt(0.75, QColor(255, 100, 0, 180))
        p_grad.setColorAt(1.0, QColor(255, 50, 0, 0))
        p.setBrush(QBrush(p_grad))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - int(glow_r), cy - int(glow_r), int(glow_r * 2), int(glow_r * 2))

        # --- 3. EVENT HORIZON ---
        p.setBrush(QColor(0, 0, 0))
        p.drawEllipse(cx - bh_radius, cy - bh_radius, bh_radius * 2, bh_radius * 2)

        # --- 4. ACCRETION DISK ---
        def draw_ring(radius, width, opacity_mult, is_back):
            grad = QLinearGradient(cx - radius * 1.5, cy, cx + radius * 1.5, cy)
            grad.setColorAt(0.0, QColor(200, 220, 255, 0))
            grad.setColorAt(0.2, QColor(150, 200, 255, int(180 * opacity_mult)))
            grad.setColorAt(0.5, QColor(255, 180, 50, int(220 * opacity_mult)))
            grad.setColorAt(0.8, QColor(255, 50, 0, int(140 * opacity_mult)))
            grad.setColorAt(1.0, QColor(255, 0, 0, 0))
            p.setPen(QPen(QBrush(grad), width))
            warp_y = radius * 0.8 if is_back else 0
            rect_h = radius * disk_tilt
            p.save()
            p.translate(cx, cy)
            p.rotate(15 + math.sin(phase) * 2)
            if is_back:
                p.drawArc(int(-radius * 1.5), int(-rect_h - warp_y), int(radius * 3), int(rect_h * 2), 0, 180 * 16)
                p.drawArc(int(-radius * 1.5), int(-rect_h + warp_y), int(radius * 3), int(rect_h * 2), 180 * 16, 180 * 16)
            else:
                p.drawArc(int(-radius * 1.5), int(-rect_h), int(radius * 3), int(rect_h * 2), 180 * 16, 180 * 16)
            p.restore()

        for i in range(10):
            r = bh_radius * 1.3 + i * 8
            draw_ring(r, 4, (10 - i) / 10.0, True)
        for i in range(10):
            r = bh_radius * 1.3 + i * 8
            draw_ring(r, 6, (10 - i) / 10.0, False)

        # --- 5. SWIRLING PARTICLES ---
        for part in self.particles:
            gravity = (bh_radius * 150) / (part['dist'] * part['dist'] + 100)
            part['speed'] = 0.01 + gravity * 0.005
            part['angle'] += part['speed']
            part['dist'] -= 0.5 * gravity
            if part['dist'] < bh_radius:
                part['dist'] = random.uniform(w * 0.5, w * 0.8)
                part['angle'] = random.uniform(0, math.pi * 2)
            cos_a = math.cos(part['angle'])
            sin_a = math.sin(part['angle'])
            x = cx + cos_a * part['dist']
            y = cy + sin_a * part['dist'] * disk_tilt
            if sin_a < 0:
                dist_to_center = abs(cos_a * part['dist'])
                if dist_to_center < bh_radius * 1.5:
                    warp = (bh_radius * 0.8) * (1.0 - dist_to_center / (bh_radius * 1.5))
                    y -= warp
            beaming = 1.0 + max(0, (cx - x) / (w * 0.5))
            alpha = int(min(255, 180 * beaming))
            trail_len = 0.1 * (1.0 + gravity)
            tx = cx + math.cos(part['angle'] - trail_len) * part['dist']
            ty = cy + math.sin(part['angle'] - trail_len) * part['dist'] * disk_tilt
            if sin_a < 0 and abs(math.cos(part['angle'] - trail_len) * part['dist']) < bh_radius * 1.5:
                 tx_dist = abs(math.cos(part['angle'] - trail_len) * part['dist'])
                 ty -= (bh_radius * 0.8) * (1.0 - tx_dist / (bh_radius * 1.5))
            alpha_f = max(0.0, min(1.0, alpha / 255.0))
            color = QColor.fromHsvF(max(0.0, min(1.0, part['hue'])), 0.7, 1.0, alpha_f)
            p.setPen(QPen(color, part['size'], Qt.SolidLine, Qt.RoundCap))
            p.drawLine(int(x), int(y), int(tx), int(ty))

        # --- 6. CORE GLOW ---
        overlay = QRadialGradient(cx, cy, bh_radius * 1.1)
        overlay.setColorAt(0.9, QColor(0, 0, 0, 255))
        overlay.setColorAt(1.0, QColor(255, 150, 0, 0))
        p.setBrush(QBrush(overlay))
        p.drawEllipse(cx - bh_radius - 5, cy - bh_radius - 5, bh_radius * 2 + 10, bh_radius * 2 + 10)

        # --- 7. POLAR JETS ---
        jet_height = h * 0.4
        jet_width = bh_radius * 0.3
        for side in [-1, 1]:
            jet_grad = QLinearGradient(cx, cy, cx, cy + side * jet_height)
            jet_grad.setColorAt(0.0, QColor(255, 255, 255, 0))
            jet_grad.setColorAt(0.2, QColor(100, 150, 255, 100))
            jet_grad.setColorAt(1.0, QColor(50, 50, 255, 0))
            p.save()
            p.translate(cx, cy)
            p.rotate(15 + math.sin(phase) * 2)
            p.setBrush(QBrush(jet_grad))
            p.setPen(Qt.NoPen)
            p.drawEllipse(int(-jet_width/2), int(side > 0 and 0 or -jet_height), int(jet_width), int(jet_height))
            p.restore()

        # --- 8. TECHNICAL READOUT ---
        p.setPen(QColor(0, 255, 255, 150))
        p.setFont(QFont("Consolas", 10))
        mass = 4.1e6 + math.sin(phase) * 1000
        spin = 0.92 + math.cos(phase * 0.5) * 0.01
        p.drawText(20, h - 60, f"SINGULARITY MASS: {mass:.2f} M_SOL")
        p.drawText(20, h - 40, f"SPIN PARAMETER: {spin:.4f} a/M")
        p.drawText(20, h - 20, f"EVENT HORIZON: {bh_radius} km (Simulated)")
