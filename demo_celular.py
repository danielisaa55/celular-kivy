"""App sencilla para probar el celular virtual (celular.py)."""

import celular  # abre la app dentro del celular (va antes de Kivy)

from kivy.app import App
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

# Fondo claro
Window.clearcolor = (0.95, 0.96, 0.98, 1)


class DemoApp(App):
    title = "Demo"

    def build(self):
        raiz = BoxLayout(orientation="vertical", padding=dp(24), spacing=dp(16))

        raiz.add_widget(Label(
            text="Mi primera app",
            font_size=sp(28),
            bold=True,
            color=(0.1, 0.1, 0.15, 1),
            size_hint_y=None,
            height=dp(56),
        ))

        self.nombre = TextInput(
            hint_text="Escribe tu nombre",
            multiline=False,
            font_size=sp(16),
            padding=(dp(12), dp(12)),
            size_hint_y=None,
            height=dp(48),
        )
        raiz.add_widget(self.nombre)

        boton = Button(text="Saludar", font_size=sp(16), size_hint_y=None, height=dp(48))
        boton.bind(on_release=self.saludar)
        raiz.add_widget(boton)

        self.saludo = Label(
            text="",
            font_size=sp(18),
            color=(0.1, 0.1, 0.15, 1),
            size_hint_y=None,
            height=dp(40),
        )
        raiz.add_widget(self.saludo)

        raiz.add_widget(Widget())  # empuja todo hacia arriba
        return raiz

    def saludar(self, *_):
        nombre = self.nombre.text.strip() or "mundo"
        self.saludo.text = f"¡Hola, {nombre}!"


if __name__ == "__main__":
    DemoApp().run()
