import random
import math
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt
from effects import BaseEffect

class StarfieldEffect(BaseEffect):
    EFFECT_NAME = "starfield"
    
    def __init__(self):
        super().__init__()
        self.stars = None

    def draw(self, p, w, h, phase):
        if self.stars is None:
            self.stars = []
            for _ in range(200):
                self.stars.append([random.uniform(0, w), random.uniform(0, h), random.uniform(1, 4)])

        if self.show_background:
            p.fillRect(0, 0, w, h, QColor(5, 5, 15))
        
        for star in self.stars:
            # Move stars
            star[0] = (star[0] + star[2]) % w
            
            size = star[2]
            alpha = int(150 + 105 * math.sin(phase * 10 + star[0] * 0.01))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, alpha))
            p.drawEllipse(int(star[0]), int(star[1]), int(size), int(size))
