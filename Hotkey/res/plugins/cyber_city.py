import random
from PySide6.QtGui import QColor, QLinearGradient, QBrush
from PySide6.QtCore import Qt
from effects import BaseEffect

class CyberCityEffect(BaseEffect):
    EFFECT_NAME = "cyber_city"
    
    def __init__(self):
        super().__init__()
        self.buildings = None

    def draw(self, p, w, h, phase):
        if self.buildings is None:
            self.buildings = []
            for i in range(20):
                bw = random.randint(60, 150)
                bh = random.randint(200, int(h // 1.5))
                self.buildings.append({'x': i * 100 - 100, 'w': bw, 'h': bh, 'speed': random.uniform(0.5, 1.5)})

        # Cyber sunset background
        if self.show_background:
            bg = QLinearGradient(0, 0, 0, h)
            bg.setColorAt(0.0, QColor(20, 0, 40))
            bg.setColorAt(0.6, QColor(80, 0, 80))
            bg.setColorAt(1.0, QColor(255, 50, 100))
            p.fillRect(0, 0, w, h, QBrush(bg))

        # Retro sun
        sun_y = h // 2
        sun_r = 150
        for i in range(10):
            if (phase * 20 + i) % 10 > 2:
                p.setBrush(QColor(255, 200, 0, 200 - i * 15))
                p.setPen(Qt.NoPen)
                p.drawRect(w//2 - sun_r, sun_y + i * 20, sun_r * 2, 15)

        # Buildings
        for b in self.buildings:
            b['x'] = (b['x'] - b['speed'])
            if b['x'] + b['w'] < 0: b['x'] = w
            
            # Building silhouette
            p.setBrush(QColor(10, 10, 25, 240))
            p.drawRect(int(b['x']), h - b['h'], b['w'], b['h'])
            
            # Windows
            p.setBrush(QColor(0, 255, 255, 100))
            for wx in range(int(b['x']) + 10, int(b['x'] + b['w']) - 10, 20):
                for wy in range(h - b['h'] + 10, h - 10, 30):
                    if random.random() > 0.3:
                        p.drawRect(wx, wy, 10, 15)
