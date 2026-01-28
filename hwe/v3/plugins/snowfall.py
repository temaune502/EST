import random
import math
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt
from effects import BaseEffect

class SnowfallEffect(BaseEffect):
    EFFECT_NAME = "snowfall"
    
    def __init__(self):
        super().__init__()
        self.snowflakes = None

    def draw(self, p, w, h, phase):
        if self.snowflakes is None:
            self.snowflakes = []
            for _ in range(250):
                self.snowflakes.append({
                    'x': random.uniform(0, w),
                    'y': random.uniform(-h, h),
                    'speed': random.uniform(1, 3),
                    'size': random.uniform(2, 5),
                    'drift': random.uniform(0.5, 1.5),
                    'opacity': random.randint(100, 255)
                })

        p.setPen(Qt.NoPen)
        for s in self.snowflakes:
            # Update position
            s['y'] += s['speed']
            s['x'] += math.sin(phase * 2 + s['y'] * 0.01) * s['drift']
            
            if s['y'] > h:
                s['y'] = -20
                s['x'] = random.uniform(0, w)

            # Draw snowflake
            p.setBrush(QColor(255, 255, 255, s['opacity']))
            p.drawEllipse(int(s['x']), int(s['y']), int(s['size']), int(s['size']))
            
            # Subtle glow for larger flakes
            if s['size'] > 4:
                p.setBrush(QColor(255, 255, 255, 40))
                p.drawEllipse(int(s['x'] - 2), int(s['y'] - 2), int(s['size'] + 4), int(s['size'] + 4))
