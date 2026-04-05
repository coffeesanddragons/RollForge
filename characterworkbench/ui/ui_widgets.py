# ui/ui_widgets.py
from kivy.uix.boxlayout import BoxLayout
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.uix.label import Label


class ColoredBox(BoxLayout):
    """Caja con color de fondo"""

    def __init__(self, color=(75 / 255, 85 / 255, 99 / 255, 1), radius=6, **kwargs):
        super().__init__(**kwargs)
        self.padding = 4
        self.color = color
        self.radius = radius
        with self.canvas.before:
            Color(*self.color)
            self.rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[self.radius]
            )
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


class MontserratLabel(Label):
    def __init__(self, **kwargs):
        super().__init__(font_name="MonSemiBold", **kwargs)

