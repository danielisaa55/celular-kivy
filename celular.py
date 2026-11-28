"""Celular virtual para probar apps de Kivy en la PC.

Abre tu app dentro de un teléfono dibujado, sin modificar ninguno de tus archivos.

Instalado como librería (pip), abre la ventana del celular junto a tu editor y
la actualiza cada vez que se guarda el código:
    celular mi_app.py --vivo
    celular --preparar                         (configura VS Code en esta carpeta)

Forma fácil (sin terminal): pon estas líneas ANTES de cualquier import de Kivy
en tu app y córrela con el botón ▶ de VS Code:

    import celular
    celular.usar(modelo="iphone", escala=0.9, recargar=True)  # opcional

Por terminal, sin tocar tu app:
    python celular.py                          (usa main.py y el modelo android)
    python celular.py main.py --modelo iphone
    python celular.py main.py --escala 0.8     (si no cabe en el monitor)
    python celular.py main.py --horizontal
    python celular.py main.py --sin-barras     (app a pantalla completa)
    python celular.py main.py --recargar       (recarga automática al guardar)

Los argumentos que celular.py no reconozca se pasan a tu app.

IMPORTANTE: este archivo no importa nada de Kivy al principio. Primero hay que
preparar variables de entorno y sys.argv; Kivy se importa después.
"""

import argparse
import math
import os
import runpy
import subprocess
import sys
import tempfile
import time

# Medidas de cada modelo, en dp
MODELOS = {
    "android": {"ancho": 360, "alto": 780, "radio": 36, "estado": 24, "nav": 20, "isla": False},
    "pixel": {"ancho": 412, "alto": 915, "radio": 40, "estado": 24, "nav": 20, "isla": False},
    "iphone": {"ancho": 390, "alto": 844, "radio": 50, "estado": 47, "nav": 34, "isla": True},
    "chico": {"ancho": 360, "alto": 640, "radio": 26, "estado": 24, "nav": 20, "isla": False},
}

BISEL = 10    # grosor mínimo del marco alrededor de la pantalla (dp)
MARGEN = 24   # espacio gris alrededor del teléfono (dp)

# Copias tomadas antes de que Kivy toque los argumentos o el entorno
_ARGUMENTOS_ORIGINALES = list(sys.argv)
_ENTORNO_ORIGINAL = dict(os.environ)

# Estado compartido entre la configuración y el arranque
_estado = {"opciones": None, "medidas": None, "enganchado": False, "desde_terminal": False}

# Carpetas que la recarga automática no vigila
CARPETAS_IGNORADAS = {".venv", "venv", "__pycache__", ".git", "site-packages", "node_modules"}


# ---------------------------------------------------------------------------
# Argumentos y medidas
# ---------------------------------------------------------------------------

def leer_argumentos(argumentos):
    """Separa las opciones de celular.py de las que son para la app."""
    parser = argparse.ArgumentParser(
        prog="celular",
        description="Abre tu app de Kivy dentro de un celular virtual.",
        usage="celular [script.py] [opciones] [argumentos de tu app]",
        allow_abbrev=False,  # para no "robarle" argumentos parecidos a la app
    )
    parser.add_argument("--modelo", choices=sorted(MODELOS), default="android")
    parser.add_argument("--escala", type=float, help="pixeles por cada dp")
    parser.add_argument("--horizontal", action="store_true")
    parser.add_argument("--sin-barras", action="store_true")
    parser.add_argument("--recargar", action="store_true", help="recargar al guardar")
    parser.add_argument("--vivo", action="store_true",
                        help="ventana al lado del editor, siempre visible y con recarga")
    parser.add_argument("--preparar", action="store_true",
                        help="configurar VS Code en la carpeta actual")
    opciones, sobrantes = parser.parse_known_args(argumentos)

    if opciones.escala is not None and not 0.2 <= opciones.escala <= 4:
        parser.error("--escala debe estar entre 0.2 y 4")

    # El script es el primer argumento libre, si termina en .py
    script = "main.py"
    if sobrantes and sobrantes[0].lower().endswith((".py", ".pyw")):
        script = sobrantes.pop(0)
    return opciones, script, sobrantes


def buscar_script(script):
    """Busca el script en la carpeta actual y luego junto a celular.py."""
    candidatos = [
        os.path.abspath(script),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), script),
    ]
    for ruta in candidatos:
        if os.path.isfile(ruta):
            return ruta
    mensaje = f"No encontré el archivo '{script}'."
    if os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_celular.py")):
        mensaje += "\nPrueba con: python celular.py demo_celular.py"
    sys.exit(mensaje)


def calcular_medidas(opciones):
    """Convierte las medidas del modelo (dp) a pixeles."""
    modelo = MODELOS[opciones.modelo]
    escala = opciones.escala

    def px(dp):
        return int(round(dp * escala))

    ancho, alto = modelo["ancho"], modelo["alto"]
    if opciones.horizontal:
        ancho, alto = alto, ancho

    # Con cuerpos muy redondos el bisel debe ser más grueso; si no, la punta de
    # la pantalla (rectangular) se asoma fuera del cuerpo en las esquinas
    radio = modelo["radio"]
    bisel = px(max(BISEL, math.ceil(radio - (radio - 3) / math.sqrt(2))))
    # En horizontal la cámara va en el bisel izquierdo, así que se ensancha
    bisel_izq = bisel
    if opciones.horizontal:
        bisel_izq = px(40 if modelo["isla"] else 22)

    medidas = {
        "escala": escala,
        "pantalla_w": px(ancho),
        "pantalla_h": px(alto),
        "bisel": bisel,
        "bisel_izq": bisel_izq,
        "radio": px(modelo["radio"]),
        "estado": 0 if opciones.sin_barras else px(modelo["estado"]),
        "nav": 0 if opciones.sin_barras else px(modelo["nav"]),
        "isla": modelo["isla"],
        "horizontal": opciones.horizontal,
        "barras": not opciones.sin_barras,
    }
    medidas["cuerpo_w"] = medidas["pantalla_w"] + bisel_izq + bisel
    medidas["cuerpo_h"] = medidas["pantalla_h"] + 2 * bisel

    # El ancho de la ventana debe ser múltiplo de 4 (si no, las capturas salen chuecas)
    margen = px(MARGEN)
    medidas["ventana_w"] = int(math.ceil((medidas["cuerpo_w"] + 2 * margen) / 4.0)) * 4
    medidas["ventana_h"] = int(math.ceil((medidas["cuerpo_h"] + 2 * margen) / 4.0)) * 4
    return medidas


# ---------------------------------------------------------------------------
# Datos del sistema (solo librería estándar)
# ---------------------------------------------------------------------------

def leer_bateria():
    """Porcentaje real de batería en Windows. Si no hay batería, devuelve 100."""
    if sys.platform != "win32":
        return 100
    import ctypes

    class EstadoEnergia(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", ctypes.c_ulong),
            ("BatteryFullLifeTime", ctypes.c_ulong),
        ]

    estado = EstadoEnergia()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(estado)):
        return 100
    porcentaje = estado.BatteryLifePercent
    return porcentaje if porcentaje <= 100 else 100  # 255 = desconocido


def area_de_trabajo():
    """(izquierda, arriba, derecha, abajo) del escritorio sin la barra de tareas."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    ctypes.windll.user32.SetProcessDPIAware()  # medidas en pixeles reales
    area = wintypes.RECT()
    SPI_GETWORKAREA = 0x0030
    if not ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(area), 0):
        return None
    return area.left, area.top, area.right, area.bottom


def factor_para_caber(medidas):
    """Cuánto cabe la ventana en el monitor (menor que 1 = no cabe)."""
    area = area_de_trabajo()
    if area is None:
        return 1.0
    disponible_w = area[2] - area[0]
    disponible_h = area[3] - area[1] - 32  # 32 px aprox. de barra de título
    return min(disponible_w / medidas["ventana_w"], disponible_h / medidas["ventana_h"])


def escala_para_caber(opciones):
    """La escala más grande (hasta 1.0) con la que el celular cabe en pantalla."""
    prueba = argparse.Namespace(**vars(opciones))
    prueba.escala = 1.0
    while prueba.escala > 0.2 and factor_para_caber(calcular_medidas(prueba)) < 1:
        prueba.escala = round(prueba.escala - 0.05, 2)
    return prueba.escala


def avisar_si_no_cabe(medidas, escala):
    """Sugiere una escala menor si la ventana es más grande que el monitor."""
    factor = factor_para_caber(medidas)
    if factor < 1:
        sugerida = math.floor(escala * factor * 20) / 20
        print(f"[celular] La ventana no cabe en tu monitor. Prueba con --escala {sugerida:.2f}")


def posicion_inicial(medidas, vivo):
    """Donde estaba la ventana antes de recargar o, en modo vivo, a la derecha."""
    archivo = os.environ.get("CELULAR_ARCHIVO_POS")
    if archivo:
        try:
            with open(archivo, encoding="utf-8") as f:
                izquierda, arriba = f.read().split(",")
            return int(izquierda), int(arriba)
        except (OSError, ValueError):
            pass  # todavía no se ha guardado ninguna posición
    area = area_de_trabajo() if vivo else None
    if area is None:
        return None
    return max(area[0], area[2] - medidas["ventana_w"] - 8), area[1] + 32


def ventana_con_foco():
    """Identificador de la ventana que tiene el teclado (solo Windows)."""
    if sys.platform != "win32":
        return 0
    import ctypes

    obtener = ctypes.windll.user32.GetForegroundWindow
    obtener.restype = ctypes.c_void_p
    return obtener() or 0


def devolver_foco(anterior):
    """Si al recargar esta ventana tomó el teclado, se lo regresa al editor."""
    if sys.platform != "win32" or not anterior or anterior == "0":
        return
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    duenio = wintypes.DWORD()
    user32.GetWindowThreadProcessId(ctypes.c_void_p(ventana_con_foco()), ctypes.byref(duenio))
    if duenio.value == os.getpid():
        user32.SetForegroundWindow(ctypes.c_void_p(int(anterior)))


def escribir_archivo(ruta, texto):
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto)
    except OSError:
        pass  # el supervisor ya se cerró


# ---------------------------------------------------------------------------
# El marco del teléfono (aquí ya se puede usar Kivy)
# ---------------------------------------------------------------------------

def crear_clase_marco():
    """Define el widget del teléfono. Se llama después de configurar Kivy."""
    from kivy.clock import Clock
    from kivy.core.window import Window
    from kivy.graphics import Color, Ellipse, Line, Mesh, Rectangle, RoundedRectangle
    from kivy.uix.label import Label
    from kivy.uix.stencilview import StencilView
    from kivy.uix.widget import Widget

    ESCRITORIO = (0.16, 0.16, 0.17, 1)
    METAL = (0.55, 0.56, 0.60, 1)
    CUERPO = (0.05, 0.05, 0.06, 1)

    class MarcoCelular(Widget):
        """Ocupa toda la ventana y dibuja el teléfono centrado.

        NUNCA llamar a self.canvas.clear(): los canvas de los hijos viven dentro
        de self.canvas y se borraría la app. Solo se limpian before y after.
        """

        def __init__(self, medidas, app_root, **kwargs):
            super().__init__(**kwargs)
            self.m = medidas
            self.app_root = app_root

            # La pantalla recorta todo lo que se salga de la app
            self.pantalla = StencilView(size_hint=(None, None))
            if app_root is not None:
                self.pantalla.add_widget(app_root)
            self.add_widget(self.pantalla)

            # Los textos se agregan DESPUÉS de la pantalla para quedar encima
            self.hora = None
            self.bateria = None
            self.nivel = 100
            if self.m["barras"]:
                self.hora = self._crear_etiqueta()
                self.bateria = self._crear_etiqueta()
                self.add_widget(self.hora)
                self.add_widget(self.bateria)

            self.bind(pos=self.acomodar, size=self.acomodar)
            Window.bind(clearcolor=self.acomodar)

            self.actualizar_estado()
            if self.m["barras"]:
                Clock.schedule_interval(self.actualizar_estado, 10)

        def _crear_etiqueta(self):
            etiqueta = Label(size_hint=(None, None))
            # Se asignan después para ganarle a reglas <Label> globales de la app
            etiqueta.font_size = 13 * self.m["escala"]
            etiqueta.bold = True
            return etiqueta

        def actualizar_estado(self, *_):
            """Actualiza la hora y la batería, y reacomoda los textos."""
            if self.m["barras"]:
                self.nivel = leer_bateria()
                self.hora.text = time.strftime("%H:%M")
                self.bateria.text = f"{self.nivel}%"
                for etiqueta in (self.hora, self.bateria):
                    etiqueta.texture_update()
                    etiqueta.size = etiqueta.texture_size
            self.acomodar()

        # -- Geometría y dibujo ------------------------------------------------

        def acomodar(self, *_):
            """Calcula posiciones y vuelve a dibujar todo el teléfono."""
            m = self.m
            e = m["escala"]

            # Cuerpo centrado en la ventana
            cx = int(round(self.center_x - m["cuerpo_w"] / 2))
            cy = int(round(self.center_y - m["cuerpo_h"] / 2))
            cw, ch = m["cuerpo_w"], m["cuerpo_h"]

            # Pantalla dentro del cuerpo
            px = cx + m["bisel_izq"]
            py = cy + m["bisel"]
            pw, ph = m["pantalla_w"], m["pantalla_h"]

            self.pantalla.pos = (px, py)
            self.pantalla.size = (pw, ph)
            if self.app_root is not None:
                self.app_root.pos = (px, py + m["nav"])
                self.app_root.size = (pw, ph - m["estado"] - m["nav"])

            # Color de fondo de la app y color de texto que contraste con él
            fondo = Window.clearcolor
            fondo = (0, 0, 0, 1) if fondo is None else (fondo[0], fondo[1], fondo[2], 1)
            luz = 0.299 * fondo[0] + 0.587 * fondo[1] + 0.114 * fondo[2]
            tinta = (0.08, 0.08, 0.08, 1) if luz > 0.55 else (0.96, 0.96, 0.96, 1)

            self.canvas.before.clear()
            with self.canvas.before:
                # Escritorio
                Color(*ESCRITORIO)
                Rectangle(pos=self.pos, size=self.size)
                self._dibujar_sombra(cx, cy, cw, ch)
                self._dibujar_botones(cx, cy, cw, ch)
                # Orilla metálica y cuerpo
                Color(*METAL)
                RoundedRectangle(pos=(cx, cy), size=(cw, ch), radius=[m["radio"]], segments=24)
                borde = max(1, 2 * e)
                Color(*CUERPO)
                RoundedRectangle(
                    pos=(cx + borde, cy + borde),
                    size=(cw - 2 * borde, ch - 2 * borde),
                    radius=[max(1, m["radio"] - borde)],
                    segments=24,
                )
                # Fondo de la pantalla (incluye las barras)
                Color(*fondo)
                Rectangle(pos=(px, py), size=(pw, ph))
                if m["barras"]:
                    self._dibujar_barras(px, py, pw, ph, tinta)

            self.canvas.after.clear()
            with self.canvas.after:
                self._dibujar_esquinas(px, py, pw, ph)
                self._dibujar_camara(cx, px, py, pw, ph)

        def _dibujar_sombra(self, x, y, w, h):
            """Varias capas casi transparentes forman una sombra difuminada."""
            e = self.m["escala"]
            for capa in range(8, 0, -1):
                extra = capa * 2 * e
                Color(0, 0, 0, 0.06)
                RoundedRectangle(
                    pos=(x - extra, y - extra - 6 * e),
                    size=(w + 2 * extra, h + 2 * extra),
                    radius=[self.m["radio"] + extra],
                    segments=24,
                )

        def _dibujar_botones(self, x, y, w, h):
            """Volumen (dos) y encendido, asomando por la orilla del cuerpo."""
            e = self.m["escala"]
            sale = 4 * e      # lo que sobresale del cuerpo
            grueso = 8 * e    # la parte interior queda tapada por el cuerpo
            radio = [2 * e]
            Color(0.40, 0.41, 0.45, 1)
            if self.m["horizontal"]:
                # Volumen abajo y encendido arriba (teléfono girado a la izquierda)
                for inicio in (0.18, 0.28):
                    RoundedRectangle(pos=(x + w * inicio, y - sale), size=(w * 0.08, grueso), radius=radio)
                RoundedRectangle(pos=(x + w * 0.25, y + h + sale - grueso), size=(w * 0.11, grueso), radius=radio)
            else:
                # Volumen a la izquierda y encendido a la derecha
                for inicio in (0.74, 0.64):
                    RoundedRectangle(pos=(x - sale, y + h * inicio), size=(grueso, h * 0.08), radius=radio)
                RoundedRectangle(pos=(x + w + sale - grueso, y + h * 0.64), size=(grueso, h * 0.11), radius=radio)

        def _dibujar_barras(self, px, py, pw, ph, tinta):
            """Hora, batería y píldora de gestos."""
            m = self.m
            e = m["escala"]
            centro_y = py + ph - m["estado"] / 2

            # En iPhone el margen es mayor por las esquinas más redondas
            margen = (32 if m["isla"] else 20) * e

            self.hora.color = tinta
            self.bateria.color = tinta
            self.hora.pos = (int(px + margen), int(centro_y - self.hora.height / 2))

            # Icono de batería pegado a la derecha, con el porcentaje a su izquierda
            iw, ih = 20 * e, 10 * e
            ix = px + pw - margen - iw
            iy = centro_y - ih / 2
            self.bateria.pos = (int(ix - 5 * e - self.bateria.width), int(centro_y - self.bateria.height / 2))

            Color(*tinta)
            Line(rectangle=(ix, iy, iw, ih), width=max(1, e))
            Rectangle(pos=(ix + iw + e, iy + ih * 0.25), size=(2 * e, ih * 0.5))
            relleno = (iw - 4 * e) * self.nivel / 100
            if self.nivel <= 20:
                Color(0.90, 0.22, 0.20, 1)
            Rectangle(pos=(ix + 2 * e, iy + 2 * e), size=(relleno, ih - 4 * e))

            # Píldora de la barra de navegación
            Color(*tinta)
            ancho = pw * (0.20 if m["horizontal"] else 0.34)
            alto = 5 * e
            RoundedRectangle(
                pos=(px + (pw - ancho) / 2, py + (m["nav"] - alto) / 2),
                size=(ancho, alto),
                radius=[alto / 2],
            )

        def _dibujar_esquinas(self, px, py, pw, ph):
            """Tapa las cuatro esquinas de la pantalla (el StencilView recorta recto)."""
            m = self.m
            r = max(0, m["radio"] - m["bisel"])
            pasos = 16
            Color(*CUERPO)
            # (punta x, punta y, dirección x, dirección y hacia adentro)
            esquinas = (
                (px, py, 1, 1),
                (px + pw, py, -1, 1),
                (px + pw, py + ph, -1, -1),
                (px, py + ph, 1, -1),
            )
            for ex, ey, dx, dy in esquinas:
                centro_x, centro_y = ex + dx * r, ey + dy * r
                vertices = [ex, ey, 0, 0]  # la punta de la esquina
                for paso in range(pasos + 1):
                    angulo = (math.pi / 2) * paso / pasos
                    vertices += [
                        centro_x - dx * r * math.cos(angulo),
                        centro_y - dy * r * math.sin(angulo),
                        0,
                        0,
                    ]
                Mesh(vertices=vertices, indices=list(range(pasos + 2)), mode="triangle_fan")

        def _dibujar_camara(self, cx, px, py, pw, ph):
            """Punch-hole en Android, isla negra en iPhone."""
            m = self.m
            e = m["escala"]
            if m["isla"]:
                largo, grueso = 110 * e, 30 * e
                if m["horizontal"]:
                    ancho, alto = grueso, largo
                    x = cx + (m["bisel_izq"] - ancho) / 2
                    y = py + (ph - alto) / 2
                else:
                    ancho, alto = largo, grueso
                    x = px + (pw - ancho) / 2
                    y = py + ph - alto - 9 * e
                Color(0, 0, 0, 1)
                RoundedRectangle(pos=(x, y), size=(ancho, alto), radius=[grueso / 2], segments=20)
                # Lente dentro de la isla
                lente = 11 * e
                lx = x + (ancho - lente) / 2 if m["horizontal"] else x + ancho - lente - 10 * e
                ly = y + alto - lente - 10 * e if m["horizontal"] else y + (alto - lente) / 2
                Color(0.08, 0.10, 0.18, 1)
                Ellipse(pos=(lx, ly), size=(lente, lente))
            else:
                d = 12 * e
                if m["horizontal"]:
                    x = cx + (m["bisel_izq"] - d) / 2
                    y = py + (ph - d) / 2
                else:
                    x = px + (pw - d) / 2
                    y = py + ph - 12 * e - d / 2
                Color(0.22, 0.23, 0.26, 1)
                Ellipse(pos=(x - e, y - e), size=(d + 2 * e, d + 2 * e))
                Color(0, 0, 0, 1)
                Ellipse(pos=(x, y), size=(d, d))
                Color(0.10, 0.14, 0.28, 1)
                Ellipse(pos=(x + d * 0.3, y + d * 0.3), size=(d * 0.4, d * 0.4))

    return MarcoCelular


# ---------------------------------------------------------------------------
# Arranque de la app dentro del celular
# ---------------------------------------------------------------------------

def configurar_kivy(opciones):
    """Densidad y ventana. Conviene llamarla ANTES de importar Kivy."""
    if opciones.escala is None:
        opciones.escala = escala_para_caber(opciones) if opciones.vivo else 1.0
    medidas = calcular_medidas(opciones)

    # 1. Densidad real: dp(1) = escala pixeles
    os.environ["KIVY_METRICS_DENSITY"] = str(opciones.escala)
    os.environ["KIVY_DPI"] = str(160 * opciones.escala)

    # 3. Configuración de la ventana
    from kivy.config import Config

    Config.set("graphics", "width", str(medidas["ventana_w"]))
    Config.set("graphics", "height", str(medidas["ventana_h"]))
    Config.set("graphics", "resizable", "0")
    Config.set("graphics", "fullscreen", "0")
    Config.set("input", "mouse", "mouse,multitouch_on_demand")

    posicion = posicion_inicial(medidas, opciones.vivo)
    if posicion is not None:
        Config.set("graphics", "position", "custom")
        Config.set("graphics", "left", str(posicion[0]))
        Config.set("graphics", "top", str(posicion[1]))

    # Si Kivy ya había cargado las medidas, se corrigen aquí
    if "kivy.metrics" in sys.modules:
        from kivy.metrics import Metrics

        Metrics.density = opciones.escala
        Metrics.dpi = 160 * opciones.escala

    _estado["opciones"] = opciones
    _estado["medidas"] = medidas


def enganchar_arranque():
    """Reemplaza App._run_prepare para meter la app dentro del celular."""
    if _estado["enganchado"]:
        return
    _estado["enganchado"] = True

    # 4. Enganche del arranque
    from kivy.app import App

    preparar_original = App._run_prepare

    def preparar_en_celular(app):
        preparar_original(app)

        from kivy.base import EventLoop
        from kivy.core.window import Window

        ventana = EventLoop.window
        if ventana is None:
            return

        opciones, medidas = _estado["opciones"], _estado["medidas"]
        avisar_si_no_cabe(medidas, opciones.escala)
        MarcoCelular = crear_clase_marco()

        raiz = app.root
        if raiz is not None and raiz in ventana.children:
            ventana.remove_widget(raiz)

        # La app pudo haber cambiado el tamaño de la ventana
        Window.size = (medidas["ventana_w"], medidas["ventana_h"])

        # Lo que la app haya puesto en la ventana (p. ej. un Popup en on_start)
        # debe quedar por encima del celular
        encima = list(ventana.children)
        for widget in encima:
            ventana.remove_widget(widget)
        ventana.add_widget(MarcoCelular(medidas, raiz))
        for widget in reversed(encima):
            ventana.add_widget(widget)

        ventana.set_title(f"{app.get_application_name()} — 📱 {opciones.modelo}")

        if opciones.vivo:
            ventana.always_on_top = True  # que el editor no la tape

        # Avisos para el supervisor de la recarga
        from kivy.clock import Clock

        listo = os.environ.get("CELULAR_LISTO")
        if listo:
            def avisar_listo(*_):
                devolver_foco(os.environ.get("CELULAR_FOCO"))
                escribir_archivo(listo, "ok")

            Clock.schedule_once(avisar_listo, 0.4)
        archivo_pos = os.environ.get("CELULAR_ARCHIVO_POS")
        if archivo_pos:
            Clock.schedule_interval(
                lambda *_: escribir_archivo(archivo_pos, f"{ventana.left},{ventana.top}"), 0.5
            )

    App._run_prepare = preparar_en_celular


def ejecutar_app(opciones, ruta_script, sobrantes):
    """Modo terminal: configura Kivy y corre el script del usuario."""
    # Evita que Kivy interprete los argumentos que son para la app
    os.environ["KIVY_NO_ARGS"] = "1"

    # 2. La app ve su propio nombre y sus propios argumentos
    sys.argv = [ruta_script] + sobrantes

    # La carpeta de la app debe estar lista antes de importar Kivy
    carpeta = os.path.dirname(ruta_script)
    os.chdir(carpeta)
    sys.path.insert(0, carpeta)

    # Si la app también tiene "import celular", debe recibir este mismo módulo
    # para no activar el celular dos veces
    _estado["desde_terminal"] = True
    sys.modules["celular"] = sys.modules[__name__]

    configurar_kivy(opciones)
    enganchar_arranque()

    # 5. Correr la app como si se hubiera ejecutado directamente
    runpy.run_path(ruta_script, run_name="__main__")


# ---------------------------------------------------------------------------
# Recarga automática (supervisor)
# ---------------------------------------------------------------------------

def tomar_foto_archivos(carpetas):
    """Fecha de modificación de todos los .py y .kv de las carpetas dadas."""
    foto = {}
    for carpeta in carpetas:
        for actual, subcarpetas, archivos in os.walk(carpeta):
            # Modificar la lista en su lugar evita entrar en esas carpetas
            subcarpetas[:] = [
                s for s in subcarpetas
                if s not in CARPETAS_IGNORADAS
                and not s.startswith(".")
                and not os.path.isfile(os.path.join(actual, s, "pyvenv.cfg"))  # entornos virtuales
            ]
            for nombre in archivos:
                if nombre.lower().endswith((".py", ".kv")):
                    ruta = os.path.join(actual, nombre)
                    try:
                        foto[ruta] = os.stat(ruta).st_mtime_ns
                    except OSError:
                        pass  # el archivo desapareció mientras se revisaba
    return foto


def cerrar_proceso(proceso):
    """Cierra el subproceso; si no responde, lo mata."""
    if proceso is None or proceso.poll() is not None:
        return
    proceso.terminate()
    try:
        proceso.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proceso.kill()
        proceso.wait()


def revisar_sintaxis(rutas):
    """Devuelve el primer error de sintaxis de los .py dados, o None."""
    for ruta in rutas:
        if not ruta.lower().endswith(".py"):
            continue
        try:
            with open(ruta, "rb") as f:
                compile(f.read(), ruta, "exec")
        except (SyntaxError, ValueError) as error:
            linea = getattr(error, "lineno", "?")
            mensaje = getattr(error, "msg", error)
            return f"{os.path.basename(ruta)}, línea {linea}: {mensaje}"
        except OSError:
            pass
    return None


def supervisar(comando, ruta_script, entorno=None):
    """Lanza la app como subproceso y la actualiza cuando cambia el código.

    La ventana anterior se queda en pantalla hasta que la nueva está lista. Si el
    código nuevo tiene errores, se sigue viendo la última versión que funcionó.
    """
    carpetas = [os.path.dirname(ruta_script)]
    print("[celular] Recarga automática activada. Ctrl+C para salir.", flush=True)

    with tempfile.TemporaryDirectory(prefix="celular_") as temporal:
        base = dict(os.environ if entorno is None else entorno)
        base["CELULAR_HIJO"] = "1"  # el subproceso no debe supervisarse a sí mismo
        base["CELULAR_ARCHIVO_POS"] = os.path.join(temporal, "posicion.txt")
        lanzamientos = 0
        actual = None  # la ventana que se está viendo
        nuevo = None   # la que está arrancando
        senal = ""     # archivo que crea la nueva cuando está lista

        def lanzar():
            nonlocal lanzamientos
            lanzamientos += 1
            archivo = os.path.join(temporal, f"listo{lanzamientos}")
            variables = dict(base, CELULAR_LISTO=archivo)
            if lanzamientos > 1:
                # Al recargar, la ventana no le quita el teclado al editor
                variables["SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN"] = "1"
                variables["CELULAR_FOCO"] = str(ventana_con_foco())
            return subprocess.Popen(comando, env=variables), archivo

        try:
            foto = tomar_foto_archivos(carpetas)
            nuevo, senal = lanzar()
            while True:
                time.sleep(0.25)

                if nuevo is not None:
                    if os.path.exists(senal):  # lista: se cierra la anterior
                        cerrar_proceso(actual)
                        actual, nuevo = nuevo, None
                    elif nuevo.poll() is not None:
                        if nuevo.returncode == 0:
                            print("[celular] La app se cerró.", flush=True)
                        else:
                            print(f"[celular] La app tronó (código {nuevo.returncode}). "
                                  "Revisa el error de arriba.", flush=True)
                        print("[celular] Esperando el siguiente guardado...", flush=True)
                        nuevo = None

                if actual is not None and actual.poll() is not None:
                    print("[celular] La app se cerró. Esperando el siguiente guardado...", flush=True)
                    actual = None

                ahora = tomar_foto_archivos(carpetas)
                if ahora == foto:
                    continue
                cambiados = [r for r in ahora if ahora[r] != foto.get(r)]
                foto = ahora
                error = revisar_sintaxis(cambiados)
                if error:
                    print(f"[celular] Aún no se actualiza: {error}", flush=True)
                    continue
                print("[celular] Cambio detectado, actualizando...", flush=True)
                cerrar_proceso(nuevo)
                nuevo, senal = lanzar()
        except KeyboardInterrupt:
            print("\n[celular] Cerrando...", flush=True)
        finally:
            cerrar_proceso(nuevo)
            cerrar_proceso(actual)


# ---------------------------------------------------------------------------
# Configuración de VS Code (celular --preparar)
# ---------------------------------------------------------------------------

AJUSTES_VSCODE = """{
    "files.autoSave": "afterDelay",
    "files.autoSaveDelay": 700
}
"""

LANZADOR_VSCODE = """{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "📱 Vista en vivo",
            "type": "debugpy",
            "request": "launch",
            "module": "celular",
            "args": ["${file}", "--vivo"],
            "cwd": "${workspaceFolder}",
            "console": "integratedTerminal"
        }
    ]
}
"""


def preparar_vscode():
    """Crea .vscode/ con autoguardado y la vista en vivo, sin pisar archivos."""
    os.makedirs(".vscode", exist_ok=True)
    for nombre, contenido in (("settings.json", AJUSTES_VSCODE), ("launch.json", LANZADOR_VSCODE)):
        ruta = os.path.join(".vscode", nombre)
        if os.path.exists(ruta):
            print(f"[celular] {ruta} ya existe y no se modificó. Agrega a mano:\n{contenido}")
        else:
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(contenido)
            print(f"[celular] Creado {ruta}")


# ---------------------------------------------------------------------------
# Modo "import celular" (para correr la app con el botón ▶)
# ---------------------------------------------------------------------------

def en_telefono_real():
    """En un celular de verdad (Android o iOS) no hay que simular nada."""
    return "ANDROID_ARGUMENT" in os.environ or sys.platform == "ios"


def usar(modelo="android", escala=None, horizontal=False, sin_barras=False,
         recargar=False, vivo=False):
    """Cambia las opciones del celular. Llamar justo después de "import celular".

    Si la app se abrió con "python celular.py ...", mandan las opciones de la
    terminal y esta función no hace nada.
    """
    if _estado["desde_terminal"] or en_telefono_real():
        return
    if modelo not in MODELOS:
        raise ValueError(f"Modelo desconocido: {modelo!r}. Usa uno de: {', '.join(sorted(MODELOS))}")
    if escala is not None and not 0.2 <= escala <= 4:
        raise ValueError("La escala debe estar entre 0.2 y 4")

    if (recargar or vivo) and os.environ.get("CELULAR_HIJO") != "1":
        ruta = os.path.abspath(_ARGUMENTOS_ORIGINALES[0])
        supervisar([sys.executable, ruta] + _ARGUMENTOS_ORIGINALES[1:], ruta, _ENTORNO_ORIGINAL)
        sys.exit(0)

    opciones = argparse.Namespace(
        modelo=modelo, escala=escala, horizontal=horizontal, sin_barras=sin_barras, vivo=vivo
    )
    configurar_kivy(opciones)
    enganchar_arranque()


def main():
    # Evita que un carácter raro haga tronar la terminal de Windows
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(errors="replace")

    argumentos = sys.argv[1:]
    opciones, script, sobrantes = leer_argumentos(argumentos)
    if opciones.preparar:
        preparar_vscode()
        return
    ruta_script = buscar_script(script)

    if (opciones.recargar or opciones.vivo) and os.environ.get("CELULAR_HIJO") != "1":
        supervisar([sys.executable, os.path.abspath(__file__)] + argumentos, ruta_script)
    else:
        ejecutar_app(opciones, ruta_script, sobrantes)


def abierto_como_comando():
    """True si se ejecutó el comando "celular" que instala pip."""
    nombre = os.path.basename(sys.argv[0] if sys.argv else "").lower()
    return os.path.splitext(nombre)[0] in ("celular", "celular-script") and not nombre.endswith(".pyc")


if __name__ == "__main__":
    main()
elif not abierto_como_comando() and not en_telefono_real():
    # Alguien hizo "import celular": se activa con las opciones por defecto
    if "kivy.core.window" in sys.modules:
        print('[celular] Pon "import celular" ANTES de los imports de Kivy.')
    usar()
