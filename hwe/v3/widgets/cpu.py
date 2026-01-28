from PySide6.QtGui import QPainter, QColor, QFont
from PySide6.QtCore import Qt
import psutil
from widgets import BaseWidget

class CPUUsageWidget(BaseWidget):
    WIDGET_NAME = "cpu"
    
    def draw(self, p: QPainter, w: int, h: int, phase: float = 0.0):
        cpu = psutil.cpu_percent()
        text = f"CPU: {cpu}%"
        
        p.setFont(QFont("Consolas", self.config.get('font_size', 12)))
        metrics = p.fontMetrics()
        th = metrics.height()
        
        start_x, start_y = self.get_pos(w, h, 120, th + 10)
        
        p.setBrush(QColor(50, 50, 50, 100))
        p.setPen(Qt.NoPen)
        p.drawRect(start_x, start_y + th + 2, 100, 4)
        
        p.setBrush(QColor(0, 255, 100, 200) if cpu < 70 else QColor(255, 50, 50, 200))
        p.drawRect(start_x, start_y + th + 2, int(cpu), 4)
        
        p.setPen(QColor(255, 255, 255, 200))
        p.drawText(start_x, start_y + th, text)
