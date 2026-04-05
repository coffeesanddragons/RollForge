from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.metrics import dp


class DungeonCraftUI(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.orientation = "vertical"
        self.spacing = dp(6)

        self.add_widget(Label(text="Sistema: DungeonCraft"))
        self.add_widget(Label(text="Aquí van stats especiales"))
