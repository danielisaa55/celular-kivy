---
name: celular-kivy
description: Prueba apps de Kivy en la PC dentro de un celular virtual (Android o iPhone), sin emulador ni teléfono. Úsalo cuando se quiera ver, probar o capturar la interfaz de una app Kivy con proporciones de celular.
---

# Celular virtual para Kivy

`celular.py` (junto a este archivo) abre una app de Kivy dentro de un teléfono dibujado, sin modificarla.

## Instalar como librería y ver en vivo

En cualquier PC con Python:

    pip install https://github.com/danielisaa55/celular-kivy/archive/refs/heads/main.zip

En la carpeta de tu proyecto:

    celular --preparar          # una vez: autoguardado y configuración de VS Code
    celular mi_app.py --vivo    # ventana del celular junto al editor

Escribe en tu código y el celular se actualiza solo. Si el código tiene un error, se queda la última versión que funcionó y el error sale en la terminal.
Si `celular` no se reconoce como comando, usa `python -m celular`.

## Forma fácil: `import celular`

Copia `celular.py` junto a tu app, agrega estas líneas **antes de cualquier import de Kivy** y córrela con el botón ▶:

```python
import celular
celular.usar(modelo="iphone", escala=0.9, recargar=True)  # opcional

from kivy.app import App
```

`usar()` acepta `modelo`, `escala`, `horizontal`, `sin_barras` y `recargar`. En un Android o iOS real no hace nada.

## Cómo usarlo por terminal

Desde la carpeta del proyecto, con el Python que tiene Kivy instalado:

    python <carpeta de esta skill>/celular.py main.py

Opciones: `--modelo android|pixel|iphone|chico`, `--escala 0.8`, `--horizontal`,
`--sin-barras`, `--recargar`. Los demás argumentos se pasan a la app.

Si no hay una app para probar, usa `demo_celular.py`.

## Límites

- Los `Popup` y `ModalView` se abren sobre toda la ventana, no dentro del celular.
- `Window.width` y `Window.height` devuelven el tamaño de la ventana completa.
- No simula el teclado en pantalla, los gestos ni el rendimiento real.
