# 📱 Celular virtual para Kivy

Prueba tus apps de Kivy en la PC dentro de un teléfono dibujado, sin emulador y sin celular físico.

## Requisitos

Python 3 y Kivy (probado en Windows con Python 3.13 y Kivy 2.3.2). Sin más dependencias.

    pip install kivy

## Instalar como librería y ver en vivo

En cualquier PC con Python:

    pip install https://github.com/danielisaa55/celular-kivy/archive/refs/heads/main.zip

En la carpeta de tu proyecto:

    celular --preparar          # una vez: autoguardado y configuración de VS Code
    celular mi_app.py --vivo    # ventana del celular junto al editor

Escribe en tu código y el celular se actualiza solo. Si el código tiene un error, se queda la última versión que funcionó y el error sale en la terminal.
Si `celular` no se reconoce como comando, usa `python -m celular`.

## Abrirlo en cualquier PC (Windows)

1. Instala [Python](https://www.python.org/downloads/) (marca *Add python.exe to PATH*).
2. En este repositorio pulsa **Code → Download ZIP** y descomprime la carpeta.
3. Haz doble clic en `ejecutar.bat`. La primera vez instala Kivy (necesita internet).

Para abrir tu app, arrastra tu archivo `.py` sobre `ejecutar.bat`.

En VS Code: abre la carpeta, instala la extensión **Python** y presiona **F5** con tu archivo abierto.

## Forma fácil: `import celular`

Copia `celular.py` junto a tu app, agrega estas líneas **antes de cualquier import de Kivy** y córrela con el botón ▶:

```python
import celular
celular.usar(modelo="iphone", escala=0.9, recargar=True)  # opcional

from kivy.app import App
```

`usar()` acepta `modelo`, `escala`, `horizontal`, `sin_barras` y `recargar`. En un Android o iOS real no hace nada.

## Uso por terminal

    python celular.py demo_celular.py
    python celular.py main.py --modelo iphone
    python celular.py main.py --escala 0.8      # si no cabe en el monitor
    python celular.py main.py --horizontal
    python celular.py main.py --sin-barras      # app a pantalla completa
    python celular.py main.py --recargar        # recarga automática al guardar

Los argumentos que `celular.py` no reconozca se pasan a tu app.

| Modelo | Pantalla (dp) |
|---|---|
| `android` | 360 x 780 |
| `pixel` | 412 x 915 |
| `iphone` | 390 x 844 |
| `chico` | 360 x 640 |

## Usarlo como skill de Claude Code

Clona este repositorio en `~/.claude/skills/celular-kivy`.

## Límites

- Los `Popup` y `ModalView` se abren sobre toda la ventana, no dentro del celular.
- El código que use `Window.width` o `Window.height` toma la ventana completa.
- No simula el teclado en pantalla, los gestos ni el rendimiento real.
