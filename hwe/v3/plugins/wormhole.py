import random
import math
from PySide6.QtGui import QColor, QRadialGradient, QBrush, QPen
from PySide6.QtCore import Qt
from effects import BaseEffect

class WormholeEffect(BaseEffect):
    EFFECT_NAME = "wormhole"
    
    def __init__(self):
        super().__init__()
        self.particles = None
        self.rings = None

    def draw(self, p, w, h, phase):
        cx, cy = w // 2, h // 2
        
        if self.particles is None:
            self.particles = []
            for _ in range(300):
                self.particles.append({
                    'angle': random.uniform(0, math.pi * 2),
                    'dist_factor': random.uniform(0.1, 1.0),
                    'z': random.uniform(0, 1000),
                    'speed': random.uniform(5, 15),
                    'hue': random.uniform(0.5, 0.8) # Blue to Purple
                })
            
            self.rings = []
            for i in range(10):
                self.rings.append({
                    'z': i * 100,
                    'hue': (0.6 + i * 0.03) % 1.0
                })

        # Deep space background
        if self.show_background:
            p.fillRect(0, 0, w, h, QColor(0, 0, 5))

        # Sort particles by Z for basic depth
        self.particles.sort(key=lambda x: x['z'], reverse=True)

        # 1. Draw Nebula Glow (Radial)
        grad = QRadialGradient(cx, cy, max(w, h) // 2)
        grad.setColorAt(0, QColor(40, 0, 80, 100))
        grad.setColorAt(1, Qt.transparent)
        p.setBrush(QBrush(grad))
        p.setPen(Qt.NoPen)
        p.drawEllipse(0, 0, w, h)

        # 2. Draw Rings
        for r in self.rings:
            r['z'] -= 2 # Move rings towards viewer
            if r['z'] < 1: r['z'] = 1000
            
            # Perspective
            scale = 1000 / r['z']
            radius = 100 * scale
            
            # Distance fade
            alpha_f = max(0.0, min(1.0, 1.0 - (r['z'] / 1000.0)))
            
            if radius < w * 2:
                p.setPen(QPen(QColor.fromHsvF(max(0.0, min(1.0, r['hue'])), 0.6, 1.0, alpha_f), max(1, int(2 * scale))))
                p.setBrush(Qt.NoBrush)
                
                # Draw ring with some rotation
                p.save()
                p.translate(cx, cy)
                p.rotate(phase * 20 + r['z'] * 0.1)
                
                # Draw octagonal/hexagonal ring for "tech" feel
                pts = []
                sides = 8
                for i in range(sides + 1):
                    ang = i * (math.pi * 2 / sides)
                    pts.append((int(radius * math.cos(ang)), int(radius * math.sin(ang))))
                
                for i in range(len(pts) - 1):
                    p.drawLine(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1])
                p.restore()

        # 3. Draw Particles (Streaks)
        for pt in self.particles:
            pt['z'] -= pt['speed']
            if pt['z'] < 1:
                pt['z'] = 1000
                pt['angle'] = random.uniform(0, math.pi * 2)

            # Perspective projection
            scale = 1000 / pt['z']
            r = (100 + pt['dist_factor'] * w) * scale
            
            x = cx + math.cos(pt['angle'] + phase * 0.5) * r
            y = cy + math.sin(pt['angle'] + phase * 0.5) * r
            
            # Previous position for streak
            prev_scale = 1000 / (pt['z'] + pt['speed'] * 2)
            prev_r = (100 + pt['dist_factor'] * w) * prev_scale
            px = cx + math.cos(pt['angle'] + (phase - 0.02) * 0.5) * prev_r
            py = cy + math.sin(pt['angle'] + (phase - 0.02) * 0.5) * prev_r
            
            # Distance fade for particles
            alpha_f = max(0.0, min(1.0, 1.0 - (pt['z'] / 1000.0)))
            color = QColor.fromHsvF(max(0.0, min(1.0, pt['hue'])), 0.4, 1.0, alpha_f)
            
            p.setPen(QPen(color, max(1, int(1.5 * scale)), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(int(x), int(y), int(px), int(py))

        # 4. Central Light
        core_grad = QRadialGradient(cx, cy, 50)
        core_grad.setColorAt(0, Qt.white)
        core_grad.setColorAt(0.5, QColor(100, 200, 255, 150))
        core_grad.setColorAt(1, Qt.transparent)
        p.setBrush(QBrush(core_grad))
        p.drawEllipse(cx - 50, cy - 50, 100, 100)
