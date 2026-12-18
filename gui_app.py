# -*- coding: utf-8 -*-
"""
Interfaz del PROFESOR.

Diseño moderno:
  · Cabecera azul con título, buscador y botones de acción
  · Dashboard con 4 tarjetas de resumen (PCs, en línea, hoy, grupos)
  · PCs en tarjetas blancas con sombra, agrupadas por fila/grupo
  · Clic derecho en cada tarjeta = menú de acciones
  · Barra de estado inferior con reloj y estado de la red
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from gui_config import COLOR_FONDO_TARJETA, COLOR_TEXTO_TITULO, COLOR_TEXTO_IP, COLOR_TEXTO_FECHA
from models import Computadora, Actividad
from database import (
    obtener_computadoras,
    agregar_computadora,
    eliminar_computadora,
    editar_computadora,
    registrar_actividad,
    obtener_actividad,
    obtener_nombre_por_ip,
    obtener_grupo_por_ip,
    eliminar_actividad,
    generar_texto_informe,
    generar_pdf_desde_json,
    formatear_tiempo,
    obtener_segundos,
    obtener_en_vivo,
    formatear_hace,
    contar_registros_hoy,
)
import os
import time
import json
import urllib.request

# ------------------------------------------------------------------
#  PALETA DE COLORES (oscura / moderna, tipo dashboard)
# ------------------------------------------------------------------
FONDO_APP   = "#0f172a"   # fondo general (slate-900)
HEADER      = "#111827"   # cabecera
HEADER_OSC  = "#0a1120"   # barra de estado / buscador
ACCENT      = "#3b82f6"   # azul de acento
ACCENT_HOV  = "#60a5fa"
TARJETA     = "#1e293b"   # tarjetas (slate-800)
HOVER_CARD  = "#263449"   # tarjeta al pasar el ratón
BORDE       = "#334155"
SOMBRA      = "#070b14"   # sombra (más oscuro que el fondo)
TEXTO       = "#e2e8f0"
TEXTO_SUAVE = "#94a3b8"
VERDE       = "#34d399"
VERDE_CLARO = "#064e3b"   # píldora "en línea"
VERDE_TXT   = "#6ee7b7"
ROJO        = "#f87171"
GRIS_PILL   = "#334155"
GRIS_TXT    = "#cbd5e1"

# Píldoras / botones pequeños sobre fondo oscuro
PILL_AZUL_BG, PILL_AZUL_TX = "#172554", "#60a5fa"
PILL_GRIS_BG, PILL_GRIS_TX = "#334155", "#cbd5e1"
PILL_ROJO_BG, PILL_ROJO_TX = "#451a1a", "#fca5a5"

PALETA_GRUPOS = ["#3b82f6", "#a78bfa", "#22d3ee", "#f472b6",
                 "#fb923c", "#34d399", "#818cf8", "#facc15"]

PLACEHOLDER = "Buscar por nombre, IP o grupo..."


def _rect_redondeado(c, x0, y0, x1, y1, radio, **kw):
    """Dibuja un rectángulo de esquinas redondeadas en un Canvas."""
    r = max(2, int(radio))
    c.create_rectangle(x0 + r, y0, x1 - r, y1, **kw)
    c.create_rectangle(x0, y0 + r, x1, y1 - r, **kw)
    for (a, b) in ((x0, y0), (x1 - 2 * r, y0),
                   (x0, y1 - 2 * r), (x1 - 2 * r, y1 - 2 * r)):
        c.create_oval(a, b, a + 2 * r, b + 2 * r, **kw)


def titulo_oscuro(ventana):
    """Pinta la barra de título de Windows en oscuro (Windows 10/11).

    OJO: antes de que la ventana se muestre, GetParent() devuelve 0 y la
    llamada no tendría efecto; por eso se reintenta tras el mapeo.
    """
    import ctypes

    def _pintar():
        try:
            hwnd = ctypes.windll.user32.GetParent(ventana.winfo_id())
            if not hwnd:
                return False                # aún no está mapeada
            valor = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(valor), ctypes.sizeof(valor))
        except Exception:
            pass                            # si no se puede, no pasa nada
        return True

    try:
        ventana.update_idletasks()
    except Exception:
        pass
    if not _pintar():
        try:
            ventana.after(300, _pintar)
        except Exception:
            pass


def obtener_ips():
    """
    Lista las IPs de esta PC (para que el profesor sepa qué poner
    a los alumnos). Devuelve [(interfaz, ip, nota), ...].

    - Si hay Tailscale (u otra VPN) instalada, aparece una IP 100.x.x.x
      que sirve para recibir desde CUALQUIER red del mundo vía internet.
    """
    filas = []
    try:
        import psutil
        for nic, dirs in psutil.net_if_addrs().items():
            for d in dirs:
                if getattr(d.family, "name", "") == "AF_INET" or str(d.family) == "AddressFamily.AF_INET":
                    ip = d.address
                    if ip.startswith("127."):
                        continue
                    nota = ""
                    if ip.startswith("100."):
                        nota = "VPN (Tailscale) — sirve desde cualquier red"
                    elif ip.startswith(("192.168.", "10.")):
                        nota = "Red local del colegio"
                    elif ip.startswith("172."):
                        nota = "Red local"
                    filas.append((nic, ip, nota))
    except Exception:
        pass

    if not filas:
        # Respaldo sin psutil: la IP que usa esta PC para salir
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            filas.append(("Red", s.getsockname()[0], "Red local"))
        except Exception:
            filas.append(("Red", "127.0.0.1", "Sin red"))
        finally:
            s.close()

    # Las IPs Tailscale (100.x) primero: son las que interesan
    filas.sort(key=lambda f: (not f[1].startswith("100."), f[1]))
    return filas


class AppColegio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Control de Laboratorio - Colegio (Modo Local)")
        self.geometry("1180x780")
        self.minsize(980, 660)
        titulo_oscuro(self)

        # Configuración visual base
        self.configure(bg=FONDO_APP)
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("TFrame", background=FONDO_APP)
        self.style.configure("TLabel", background=FONDO_APP, foreground=TEXTO,
                             font=("Segoe UI", 10))
        self.style.configure("Title.TLabel", foreground="#93c5fd",
                             font=("Segoe UI", 14, "bold"))
        self.style.configure("BtnAdd.TButton", foreground="white", background=ACCENT,
                             font=("Segoe UI", 9, "bold"))
        self.style.map("BtnAdd.TButton", background=[("active", ACCENT_HOV)])

        # Widgets ttk en oscuro (entradas, combos, botones, pestañas…)
        self.style.configure("TButton", background="#273449", foreground=TEXTO,
                             font=("Segoe UI", 9), padding=(10, 5))
        self.style.map("TButton",
                       background=[("active", "#334155")],
                       foreground=[("active", TEXTO)])
        self.style.configure("TEntry", fieldbackground=TARJETA,
                             foreground=TEXTO, insertcolor=TEXTO,
                             bordercolor=BORDE, lightcolor=BORDE,
                             padding=(6, 4))
        self.style.configure("TCombobox", fieldbackground=TARJETA,
                             background="#273449", foreground=TEXTO,
                             arrowcolor=TEXTO, bordercolor=BORDE,
                             padding=(6, 4))
        self.style.map("TCombobox",
                       fieldbackground=[("readonly", TARJETA)],
                       foreground=[("readonly", TEXTO)],
                       selectbackground=[("readonly", TARJETA)],
                       selectforeground=[("readonly", TEXTO)])
        self.style.configure("TCheckbutton", background=FONDO_APP,
                             foreground=TEXTO)
        self.style.configure("TRadiobutton", background=FONDO_APP,
                             foreground=TEXTO)
        # Scrollbars en oscuro (clam: el canal del estilo "Vertical.TScrollbar"
        # es el que pinta el fondo del canal; el pulgar queda claro y se ve
        # como "grip", cosa habitual en temas oscuros)
        for prefijo in ("Vertical", "Horizontal"):
            self.style.configure(f"{prefijo}.TScrollbar",
                                 background=FONDO_APP, troughcolor=FONDO_APP,
                                 bordercolor=FONDO_APP, arrowcolor=TEXTO_SUAVE)
            self.style.map(f"{prefijo}.TScrollbar",
                           background=[("active", "#273449"),
                                       ("pressed", ACCENT)])

        # Tablas (Treeview) con el mismo estilo moderno
        self.style.configure("Treeview", background=TARJETA,
                             fieldbackground=TARJETA, foreground=TEXTO,
                             rowheight=26, font=("Segoe UI", 9))
        self.style.configure("Treeview.Heading", background="#0a1120",
                             foreground="#cbd5e1", font=("Segoe UI", 9, "bold"))
        self.style.map("Treeview",
                       background=[("selected", ACCENT)],
                       foreground=[("selected", "white")])

        # Inicializar datos (JSON) - usa SIEMPRE database.DATA_PATH
        # (con el .exe eso es junto al .exe, nunca la carpeta temporal)
        self.init_json()

        # Variables de instancia
        self.ventana_actividad_abierta = {}   # ip -> Toplevel ventana
        self.ventana_informe_abierta = False
        self.ip_seleccionado = None           # IP de la tarjeta elegida
        self._tarjetas = {}                   # ip -> widgets de su tarjeta
        self._actividad_visto = {}            # ip -> cantidad de actividades ya vistas (contador)
        self._huella_base = None              # detecta cambios en la lista
        self._clave_agente = None             # contraseña del agente (sesión)
        self._ctx_comp = None                 # PC del clic derecho
        self._dlg_agregar = None
        self._tabs = {}                       # clave -> frame de la pestaña
        self._actividad_ip = None             # PC que se ve en la pestaña Actividad

        # --- Menú superior ---
        self._crear_barra_estado()
        self._crear_cabecera()
        self._crear_dashboard()
        self._crear_notebook()
        self._crear_menu_contextual()

        # --- Servidor receptor de agentes (captura automática) ---
        import threading
        from servidor import iniciar_servidor
        threading.Thread(target=iniciar_servidor, daemon=True).start()

        # Cargar lista de grupos existentes en el combo
        self._refrescar_combo_grupos()

        self._cargar_tarjetas_iniciales()

        # Bucles de la interfaz: reloj (1 s) y datos (3 s);
        # la primera refrescada de datos es inmediata para que los
        # contadores del dashboard no empiecen en cero.
        self.after(1000, self._tick_reloj)
        self.after(0, self._bucle_datos)

        # Atajos de teclado
        self.bind("<Control-f>", lambda e: (self.entry_busqueda.focus_set(),
                                            self.entry_busqueda.select_range(0, "end")))
        self.bind("<F5>", lambda e: self._actualizar_tarjetas())

    # -----------------------------------------------------------------
    #  INICIALIZACIÓN JSON
    # -----------------------------------------------------------------
    @staticmethod
    def init_json():
        """Asegura que el archivo datos.json exista con estructura vacía."""
        from database import DATA_PATH
        if not os.path.exists(DATA_PATH):
            os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
            with open(DATA_PATH, "w", encoding="utf-8") as f:
                json.dump({"computadoras": {}, "actividades": {}}, f,
                          ensure_ascii=False, indent=2)

    # -----------------------------------------------------------------
    #  MENÚ SUPERIOR
    #  Eliminado: la barra de menú tk.Menu se ve blanca/clara y choca con el
    #  tema oscuro; todas sus funciones ya están en los botones de la cabecera.
    # -----------------------------------------------------------------
    def _crear_menu(self):
        pass

    # -----------------------------------------------------------------
    #  BARRA DE ESTADO (pie)
    # -----------------------------------------------------------------
    def _crear_barra_estado(self):
        barra = tk.Frame(self, bg=HEADER_OSC, height=28)
        barra.pack(side="bottom", fill="x")
        barra.pack_propagate(False)

        self.lbl_reloj_estado = tk.Label(
            barra, text="🕐 --:--:--", bg=HEADER_OSC, fg="#cbd5e1",
            font=("Segoe UI", 9))
        self.lbl_reloj_estado.pack(side="left", padx=(14, 0))

        self.lbl_conex_estado = tk.Label(
            barra, text="", bg=HEADER_OSC, fg="#86efac",
            font=("Segoe UI", 9, "bold"))
        self.lbl_conex_estado.pack(side="left", padx=(18, 0))

        self.lbl_senal_estado = tk.Label(
            barra, text="", bg=HEADER_OSC, fg="#93c5fd",
            font=("Segoe UI", 9))
        self.lbl_senal_estado.pack(side="left", padx=(20, 0))

        tk.Label(barra, text="Colegio · datos.json", bg=HEADER_OSC,
                 fg="#94a3b8", font=("Segoe UI", 8)).pack(side="right", padx=14)

    def _tick_reloj(self):
        try:
            self.lbl_reloj_estado.config(text="🕐 " + time.strftime("%H:%M:%S"))
        except tk.TclError:
            return
        self.after(1000, self._tick_reloj)

    def _bucle_datos(self):
        """Refresca dashboard, barra de estado y estado de las tarjetas."""
        try:
            filas = self._actualizar_stats()
            self._actualizar_barra_estado(filas)
            self._actualizar_estado_tarjetas(filas)
            if self._calcular_huella() != self._huella_base:
                self._actualizar_tarjetas()     # apareció o cambió una PC
        except tk.TclError:
            return
        self.after(3000, self._bucle_datos)

    # -----------------------------------------------------------------
    #  CABECERA (título + buscador + botones)
    # -----------------------------------------------------------------
    def _crear_cabecera(self):
        cab = tk.Frame(self, bg=HEADER, height=76)
        cab.pack(fill="x")
        cab.pack_propagate(False)

        marca = tk.Frame(cab, bg=HEADER)
        marca.pack(side="left", padx=(18, 0), pady=13)
        tk.Label(marca, text="🖥  CONTROL DE LABORATORIO",
                 bg=HEADER, fg="white",
                 font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(marca,
                 text="PCs por IP · actividad automática · monitor en vivo",
                 bg=HEADER, fg="#93c5fd",
                 font=("Segoe UI", 9)).pack(anchor="w")

        # --- Buscador ---
        marco_q = tk.Frame(cab, bg=HEADER)
        marco_q.pack(side="left", padx=(26, 0))
        tk.Label(marco_q, text="🔍", bg=HEADER, fg="#93c5fd",
                 font=("Segoe UI", 12)).pack(side="left")
        self.entry_busqueda = tk.Entry(
            marco_q, width=26, font=("Segoe UI", 10), relief="flat", bd=0,
            bg=TARJETA, fg="#7d93c9", insertbackground="white",
            highlightthickness=1, highlightbackground=BORDE)
        self.entry_busqueda.pack(side="left", ipadx=8, ipady=6, padx=(5, 0))
        self._configurar_placeholder()
        self.entry_busqueda.bind("<KeyRelease>",
                                 lambda e: self._actualizar_tarjetas())

        # --- Botones de acción ---
        acciones = tk.Frame(cab, bg=HEADER)
        acciones.pack(side="right", padx=14)
        for texto, cmd, destacado in (
            ("📡 Monitor en vivo", self._monitor_en_vivo, False),
            ("📋 Mis IPs", self._mostrar_ips, False),
            ("📄 Informes", self._mostrar_informe_general, False),
            ("➕ Agregar PC", self._abrir_dialogo_agregar, True),
        ):
            self._boton_cabecera(acciones, texto, cmd, destacado)

    def _boton_cabecera(self, parent, texto, comando, destacado=False):
        normal = ACCENT if destacado else "#1f2937"
        encima = ACCENT_HOV if destacado else "#374151"
        b = tk.Button(parent, text=texto, command=comando, bg=normal, fg="white",
                      activebackground=encima, activeforeground="white",
                      relief="flat", bd=0, padx=12, pady=7,
                      font=("Segoe UI", 9, "bold"), cursor="hand2")
        b.pack(side="left", padx=(0, 8))
        b.bind("<Enter>", lambda e: b.config(bg=encima))
        b.bind("<Leave>", lambda e: b.config(bg=normal))
        return b

    def _configurar_placeholder(self):
        e = self.entry_busqueda
        e.insert(0, PLACEHOLDER)
        e.config(fg="#7d93c9")

        def focus_in(ev):
            if e.get() == PLACEHOLDER:
                e.delete(0, tk.END)
                e.config(fg="white", insertbackground="white")

        def focus_out(ev):
            if not e.get().strip():
                e.insert(0, PLACEHOLDER)
                e.config(fg="#7d93c9")

        e.bind("<FocusIn>", focus_in)
        e.bind("<FocusOut>", focus_out)

    def _texto_busqueda(self):
        """Texto del buscador (vacío si sigue el placeholder)."""
        try:
            t = self.entry_busqueda.get().strip()
        except Exception:
            return ""
        return "" if t == PLACEHOLDER else t.lower()

    # -----------------------------------------------------------------
    #  DASHBOARD (4 tarjetas de resumen con esquinas redondeadas)
    # -----------------------------------------------------------------
    def _crear_dashboard(self):
        marco = tk.Frame(self, bg=FONDO_APP)
        marco.pack(fill="x", padx=(18, 6), pady=(16, 0))
        self._stats = {}
        defs = [
            ("total",  "💻", "PCs registradas", ACCENT,      "#dbeafe"),
            ("online", "🟢", "En línea ahora",  VERDE,       VERDE_CLARO),
            ("hoy",    "🕐", "Registros hoy",   "#ea580c",   "#ffedd5"),
            ("grupos", "📁", "Grupos / filas",  "#7c3aed",   "#ede9fe"),
        ]
        for clave, icono, etiqueta, color, claro in defs:
            self._stats[clave] = self._crear_stat(marco, icono, etiqueta,
                                                  color, claro)

    def _crear_stat(self, parent, icono, etiqueta, color, claro, clave=""):
        """Tarjeta de resumen redondeada dibujada en un Canvas.

        Binding <Button-1>: si `clave` tiene significado, navega/filtrar.
        """
        c = tk.Canvas(parent, bg=FONDO_APP, highlightthickness=0, bd=0, height=104)
        c.pack(side="left", expand=True, fill="both", padx=(0, 12))

        datos = {"canvas": c, "color": color, "claro": claro,
                "icono": icono, "etiqueta": etiqueta, "valor": "0",
                "clave": clave}

        def dibujar(ev=None):
            try:
                c.delete("todo")
                w = max(c.winfo_width(), 80)
                h = max(c.winfo_height(), 80)
                r = 14
                # borde (1 px) + relleno
                _rect_redondeado(c, 1, 1, w - 1, h - 1, r, fill=BORDE, outline="")
                _rect_redondeado(c, 2, 2, w - 2, h - 2, r - 1,
                                 fill=TARJETA, outline="")
                # círculo del icono
                c.create_oval(w - 50, 15, w - 18, 47, fill=claro, outline="",
                              tags="todo")
                c.create_text(w - 34, 31, text=icono, font=("Segoe UI", 15),
                              tags="todo")
                # valor y etiqueta
                c.create_text(18, 58, text=str(datos["valor"]), anchor="w",
                              font=("Segoe UI", 26, "bold"), fill=color,
                              tags="valor")
                c.create_text(18, 86, text=etiqueta, anchor="w",
                              font=("Segoe UI", 9), fill=TEXTO_SUAVE,
                              tags="etiqueta")
            except tk.TclError:
                pass

        # Clic en la tarjeta: navegación según la clave
        if clave:
            c.bind("<Button-1>", lambda e, k=clave: self._navegar_stat(k))
        else:
            c.bind("<Button-1>", lambda e: None)

        c.bind("<Configure>", dibujar)
        datos["dibujar"] = dibujar
        return datos

    def _navegar_stat(self, clave):
        """Navegación simple desde las tarjetas del dashboard."""
        if clave == "online":
            # Marcar todas las PC en línea en la vista de PCs
            self._resaltar_online(True)
        elif clave == "grupos":
            # Abrir filtro de grupos (usamos el combo existente)
            try:
                self.notebook.select(self._tabs.get("pcs"))
            except tk.TclError:
                pass
        elif clave == "hoy":
            # Mostrar resumen rápido de actividad de hoy
            total_hoy = contar_registros_hoy()
            mensaje = f"Registros de actividad registrados hoy: {total_hoy}"
            messagebox.showinfo("Actividad de hoy", mensaje, parent=self)
        elif clave == "total":
            # Refrescar la vista completa
            self._actualizar_tarjetas()

    def _stat_valor(self, clave, valor):
        d = self._stats.get(clave)
        if not d:
            return
        texto = str(valor)
        if d["valor"] == texto:
            return
        d["valor"] = texto
        try:
            if d["canvas"].winfo_width() > 2:
                d["dibujar"]()
        except tk.TclError:
            pass

    def _actualizar_stats(self):
        """Actualiza las 4 tarjetas. Devuelve las filas en vivo."""
        filas = obtener_en_vivo()
        comps = obtener_computadoras()
        self._stat_valor("total", len(comps))
        self._stat_valor("online", sum(1 for f in filas if f["en_linea"]))
        self._stat_valor("hoy", contar_registros_hoy())
        self._stat_valor("grupos", len({c["grupo"] for c in comps}))
        return filas

    def _actualizar_barra_estado(self, filas):
        total = len(filas)
        online = sum(1 for f in filas if f["en_linea"])
        self.lbl_conex_estado.config(
            text=f"🟢 {online} en línea  ·  {total} PC" + ("s" if total != 1 else ""))
        vistos = [f["hace"] for f in filas if f.get("hace") is not None]
        if vistos:
            self.lbl_senal_estado.config(
                text=f"📥 Última señal recibida: {formatear_hace(min(vistos))}")
        else:
            self.lbl_senal_estado.config(text="📥 Sin señales todavía")

    # -----------------------------------------------------------------
    #  PESTAÑAS: todo vive dentro de la ventana principal
    # -----------------------------------------------------------------
    def _crear_notebook(self):
        self.style.configure("TNotebook", background=FONDO_APP, borderwidth=0)
        self.style.configure("TNotebook.Tab", padding=(18, 9),
                             font=("Segoe UI", 10, "bold"),
                             background="#162134", foreground="#94a3b8")
        self.style.map("TNotebook.Tab",
                       background=[("selected", TARJETA)],
                       foreground=[("selected", TEXTO),
                                   ("active", TEXTO)])

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=18, pady=(12, 8))

        # --- Pestaña 1: PCs (tarjetas con scroll) ---
        self.frame_pcs = tk.Frame(self.notebook, bg=FONDO_APP)
        self.notebook.add(self.frame_pcs, text="🖥  PCs")
        self._tabs["pcs"] = self.frame_pcs

        self.canvas = tk.Canvas(self.frame_pcs, bg=FONDO_APP,
                                highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self.frame_pcs, orient="vertical",
                                       command=self.canvas.yview)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)

        self.frame_contenido = tk.Frame(self.canvas, bg=FONDO_APP)
        self.canvas.create_window((0, 0), window=self.frame_contenido,
                                  anchor="nw", tag="contenido")
        self.frame_contenido.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure("contenido", width=e.width))

        # Rueda del ratón sobre la zona de tarjetas
        self.bind_all("<MouseWheel>", self._rueda_ratón)

    def _pestana(self, clave, titulo, constructor=None):
        """Devuelve la pestaña (la crea si hace falta) y la selecciona."""
        frame = self._tabs.get(clave)
        # la pestaña pudo ser destruida al cambiar de PC: la recreamos
        if frame is not None:
            try:
                frame.winfo_exists()
            except tk.TclError:
                frame = None
                self._tabs.pop(clave, None)
        if frame is None:
            frame = tk.Frame(self.notebook, bg=FONDO_APP)
            self.notebook.add(frame, text=titulo)
            self._tabs[clave] = frame
        # Se selecciona ANTES de construir: si no, la pestaña está oculta y
        # los refrescos (monitor, pantalla) no pintan nada.
        try:
            self.notebook.select(frame)
        except tk.TclError:
            pass
        if constructor and not getattr(frame, "_construida", False):
            frame._construida = True
            constructor(frame)
        return frame

    def _rueda_ratón(self, event):
        try:
            if str(event.widget).startswith(str(self.canvas)):
                self.canvas.yview_scroll(-1 * (event.delta // 124), "units")
        except Exception:
            pass

    # -----------------------------------------------------------------
    #  TARJETAS POR GRUPO
    # -----------------------------------------------------------------
    def _cargar_tarjetas_iniciales(self):
        self._actualizar_tarjetas()

    @staticmethod
    def _color_grupo(nombre):
        return PALETA_GRUPOS[sum(ord(ch) for ch in str(nombre)) % len(PALETA_GRUPOS)]

    def _calcular_huella(self):
        """Huella de la lista de PCs (para detectar altas/cambios)."""
        return "|".join(f'{c["ip"]};{c["nombre"]};{c["grupo"]}'
                        for c in obtener_computadoras())

    def _actualizar_tarjetas(self):
        # Limpiar zona
        for widget in self.frame_contenido.winfo_children():
            widget.destroy()
        self._tarjetas = {}

        # Mantener el combo de grupos al día
        self._refrescar_combo_grupos()

        todas = obtener_computadoras()
        self._huella_base = "|".join(f'{c["ip"]};{c["nombre"]};{c["grupo"]}'
                                     for c in todas)

        # --- Filtro del buscador ---
        texto = self._texto_busqueda()
        computadoras = todas
        if texto:
            computadoras = [
                c for c in todas
                if texto in c["nombre"].lower()
                or texto in c["ip"].lower()
                or texto in c["grupo"].lower()
            ]

        if not computadoras:
            self._mostrar_vacio(bool(todas), texto)
            return

        # Agrupar por nombre de grupo
        grupos = {}
        for comp in computadoras:
            grupos.setdefault(comp["grupo"], []).append(comp)

        for g in sorted(grupos.keys(), key=lambda x: x.lower()):
            grupos[g].sort(key=lambda x: x["nombre"].lower())
            self._crear_seccion_grupo(g, len(grupos[g]))
            lista = grupos[g]
            i = 0
            while i < len(lista):
                par = lista[i:i + 2]
                fila = tk.Frame(self.frame_contenido, bg=FONDO_APP)
                fila.pack(fill="x", pady=(0, 12))
                for comp in par:
                    self._crear_tarjeta(fila, comp, self._color_grupo(g))
                i += 2

    def _mostrar_vacio(self, hay_pc, texto):
        marco = tk.Frame(self.frame_contenido, bg=FONDO_APP)
        marco.pack(pady=46)
        if hay_pc:
            tk.Label(marco, text="🔎", font=("Segoe UI", 42), bg=FONDO_APP
                     ).pack()
            tk.Label(marco, text="No hay PCs que coincidan con la búsqueda",
                     font=("Segoe UI", 14, "bold"), bg=FONDO_APP, fg=TEXTO
                     ).pack(pady=(12, 4))
            tk.Label(marco, text=f"Prueba con otra palabra («{texto}»).",
                     font=("Segoe UI", 10), bg=FONDO_APP, fg=TEXTO_SUAVE
                     ).pack()
        else:
            tk.Label(marco, text="🖥️", font=("Segoe UI", 46), bg=FONDO_APP
                     ).pack()
            tk.Label(marco, text="Todavía no hay computadoras",
                     font=("Segoe UI", 15, "bold"), bg=FONDO_APP, fg=TEXTO
                     ).pack(pady=(12, 4))
            tk.Label(marco,
                     text="Agrega la primera PC con el botón «➕ Agregar PC» "
                          "de arriba.",
                     font=("Segoe UI", 10), bg=FONDO_APP, fg=TEXTO_SUAVE
                     ).pack()
            b = tk.Button(marco, text="➕ Agregar PC",
                          command=self._abrir_dialogo_agregar, bg=ACCENT,
                          fg="white", activebackground=ACCENT_HOV,
                          activeforeground="white", relief="flat", bd=0,
                          padx=16, pady=8, font=("Segoe UI", 10, "bold"),
                          cursor="hand2")
            b.pack(pady=20)

    def _crear_seccion_grupo(self, nombre, n):
        """Cabecera de grupo: píldora de color + contador + línea."""
        fila = tk.Frame(self.frame_contenido, bg=FONDO_APP)
        fila.pack(fill="x", pady=(10, 8))
        color = self._color_grupo(nombre)
        tk.Label(fila, text=f"📁  {nombre}", bg=color, fg="white",
                 font=("Segoe UI", 10, "bold"), padx=12, pady=4
                 ).pack(side="left")
        tk.Label(fila, text=f"{n} PC" + ("" if n == 1 else "s"),
                 bg=FONDO_APP, fg=TEXTO_SUAVE,
                 font=("Segoe UI", 9)).pack(side="left", padx=10)
        linea = tk.Frame(fila, bg=BORDE, height=1)
        linea.pack(side="left", fill="x", expand=True, padx=(6, 0), pady=7)
        linea.pack_propagate(False)

    def _crear_tarjeta(self, parent, comp, color_grupo):
        """Tarjeta moderna de una PC (con sombra y barra de estado)."""
        ip = comp["ip"]
        nombre = comp["nombre"]
        grupo = comp["grupo"]

        # --- contenedor con sombra (2 px desplazados) ---
        caja = tk.Frame(parent, bg=SOMBRA)
        caja.pack(side="left", fill="both", expand=True, padx=(0, 12))

        tarjeta = tk.Frame(caja, bg=TARJETA, highlightbackground=BORDE,
                           highlightthickness=1, cursor="hand2")
        tarjeta.pack(fill="both", expand=True, padx=(0, 3), pady=(0, 3))

        # barra lateral de color = estado
        acento = tk.Frame(tarjeta, width=6, bg=GRIS_PILL)
        acento.pack(side="left", fill="y")
        acento.pack_propagate(False)

        cuerpo = tk.Frame(tarjeta, bg=TARJETA)
        cuerpo.pack(side="left", fill="both", expand=True,
                    padx=(0, 12), pady=10)

        # --- fila 1: nombre + estado ---
        f1 = tk.Frame(cuerpo, bg=TARJETA)
        f1.pack(fill="x")
        lbl_dot = tk.Label(f1, text="●", bg=TARJETA, fg=GRIS_PILL,
                           font=("Segoe UI", 11))
        lbl_dot.pack(side="left")
        tk.Label(f1, text="  " + nombre, bg=TARJETA, fg=TEXTO,
                 font=("Segoe UI", 12, "bold")).pack(side="left")
        lbl_estado = tk.Label(f1, text="Comprobando…", bg=GRIS_PILL, fg=GRIS_TXT,
                              font=("Segoe UI", 8, "bold"), padx=8, pady=2)
        lbl_estado.pack(side="right")

        # --- fila 2: IP + grupo + última señal ---
        f2 = tk.Frame(cuerpo, bg=TARJETA)
        f2.pack(fill="x", pady=(3, 0))
        lbl_ip = tk.Label(f2, text=ip, bg=TARJETA, fg=ACCENT,
                          font=("Segoe UI", 9, "bold"))
        lbl_ip.pack(side="left")
        lbl_grupo = tk.Label(f2, text=" " + grupo + " ",
                             bg=color_grupo + "22" if False else "#0f172a",
                             fg=color_grupo, font=("Segoe UI", 8, "bold"),
                             padx=6, pady=1)
        lbl_grupo.pack(side="left", padx=(10, 0))
        lbl_visto = tk.Label(f2, text="", bg=TARJETA, fg=TEXTO_SUAVE,
                             font=("Segoe UI", 8))
        lbl_visto.pack(side="right")

        # --- fila 3: qué tiene abierto ahora ---
        f3 = tk.Frame(cuerpo, bg=TARJETA)
        f3.pack(fill="x", pady=(4, 0))
        lbl_abre = tk.Label(f3, text="—", bg=TARJETA, fg=TEXTO_SUAVE,
                            font=("Segoe UI", 9), anchor="w")
        lbl_abre.pack(fill="x")

        # --- fila 4: botones ---
        f4 = tk.Frame(cuerpo, bg=TARJETA)
        f4.pack(fill="x", pady=(8, 0))
        btn_act = self._boton_mini(f4, "👁  Ver actividad",
                             lambda ip=ip, nombre=nombre: self._ver_actividad_ventana(ip, nombre),
                             bg=PILL_AZUL_BG, fg=PILL_AZUL_TX,
                             hover="#1e40af")
        self._boton_mini(f4, "✏️  Editar",
                         lambda: self._accion_editar_pc_dialog(
                             ip, nombre, grupo),
                         bg=PILL_GRIS_BG, fg=PILL_GRIS_TX)
        self._boton_mini(f4, "⋯", lambda: self._menu_desde_boton(ip, f4),
                         bg=PILL_GRIS_BG, fg=PILL_GRIS_TX)

        # --- recoger widgets que cambian de color al pasar el ratón ---
        bg_widgets = [tarjeta, cuerpo, f1, f2, f3, f4, lbl_dot, lbl_ip,
                      lbl_grupo, lbl_visto, lbl_abre]
        for hijo in cuerpo.winfo_children():
            if isinstance(hijo, tk.Label) and hijo not in bg_widgets:
                bg_widgets.append(hijo)
            if isinstance(hijo, tk.Frame):
                for nieto in hijo.winfo_children():
                    if isinstance(nieto, tk.Label) and nieto not in bg_widgets:
                        bg_widgets.append(nieto)

        self._tarjetas[ip] = {
            "comp": comp, "tarjeta": tarjeta, "caja": caja, "acento": acento,
            "lbl_dot": lbl_dot, "lbl_estado": lbl_estado,
            "lbl_visto": lbl_visto, "lbl_abre": lbl_abre,
            "lbl_grupo": lbl_grupo, "color_grupo": color_grupo,
            "bg_widgets": bg_widgets, "hover_job": None,
            "btn_actividad": btn_act,
        }
        # Contador inicial: cuántas actividades ya existen para esta IP
        self._actividad_visto[ip] = len(obtener_actividad(ip))

        # Clic izquierdo = seleccionar · clic derecho = menú
        self._vincular_tarjeta(tarjeta, ip)

        if self.ip_seleccionado == ip:
            tarjeta.config(highlightbackground=ACCENT)

    def _boton_mini(self, parent, texto, comando, bg=PILL_GRIS_BG,
                    fg=PILL_GRIS_TX, hover="#475569"):
        b = tk.Button(parent, text=texto, command=comando, bg=bg, fg=fg,
                      activebackground=hover, activeforeground=fg,
                      relief="flat", bd=0, padx=9, pady=3,
                      font=("Segoe UI", 8, "bold"), cursor="hand2")
        b.pack(side="left", padx=(0, 6))
        b.bind("<Enter>", lambda e: b.config(bg=hover))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    def _vincular_tarjeta(self, widget, ip):
        """Tk no propaga eventos a los hijos: hay que enlazarlos uno a uno."""
        widget.bind("<Button-1>", lambda e: self._seleccionar_tarjeta(ip))
        widget.bind("<Button-3>", lambda e, i=ip: self._menu_contextual(e, i))
        widget.bind("<Enter>", lambda e, i=ip: self._hover_tarjeta(i, True))
        widget.bind("<Leave>", lambda e, i=ip: self._hover_tarjeta(i, False))
        for hijo in widget.winfo_children():
            self._vincular_tarjeta(hijo, ip)

    def _seleccionar_tarjeta(self, ip):
        self.ip_seleccionado = ip
        for otra, t in self._tarjetas.items():
            try:
                t["tarjeta"].config(
                    highlightbackground=ACCENT if otra == ip else BORDE)
            except tk.TclError:
                pass

    def _hover_tarjeta(self, ip, dentro):
        t = self._tarjetas.get(ip)
        if not t:
            return
        job = t.get("hover_job")
        if job:
            try:
                self.after_cancel(job)
            except Exception:
                pass
            t["hover_job"] = None
        if dentro:
            self._pintar_tarjeta(ip, True)
        else:
            t["hover_job"] = self.after(90, lambda: self._pintar_tarjeta(ip, False))

    def _pintar_tarjeta(self, ip, hover):
        t = self._tarjetas.get(ip)
        if not t:
            return
        color = HOVER_CARD if hover else TARJETA
        for w in t["bg_widgets"]:
            try:
                if w.winfo_exists():
                    w.config(bg=color)
            except tk.TclError:
                pass

    # -----------------------------------------------------------------
    #  ESTADO EN VIVO DE LAS TARJETAS (sin reconstruirlas)
    # -----------------------------------------------------------------
    def _actualizar_estado_tarjetas(self, filas=None):
        if filas is None:
            filas = obtener_en_vivo()
        por_ip = {f["ip"]: f for f in filas}

        for ip, t in self._tarjetas.items():
            f = por_ip.get(ip)
            try:
                if f and f["en_linea"]:
                    t["lbl_dot"].config(fg=VERDE)
                    t["lbl_estado"].config(text="● En línea", bg=VERDE_CLARO,
                                           fg=VERDE_TXT)
                    t["acento"].config(bg=VERDE)
                    t["lbl_visto"].config(text="señal " + formatear_hace(f["hace"]))
                    if f["ventana"]:
                        texto = f"Ahora: {f['ventana']}"
                        if len(texto) > 70:
                            texto = texto[:67] + "…"
                        t["lbl_abre"].config(
                            text=texto + "  ·  " + formatear_hace(f["desde"]),
                            fg=TEXTO)
                    else:
                        t["lbl_abre"].config(text="Ahora: … detectando",
                                             fg=TEXTO_SUAVE)
                else:
                    t["lbl_dot"].config(fg=ROJO)
                    t["lbl_estado"].config(text="● Sin conexión", bg=GRIS_PILL,
                                           fg=GRIS_TXT)
                    t["acento"].config(bg=GRIS_PILL)
                    visto = (f or {}).get("hace")
                    t["lbl_visto"].config(
                        text=("sin señal " + formatear_hace(visto))
                        if visto is not None else "sin señal")
                    t["lbl_abre"].config(text="—", fg=TEXTO_SUAVE)

                # Contador de actividades nuevas en el botón
                try:
                    total = len(obtener_actividad(ip))
                    visto = self._actividad_visto.get(ip, 0)
                    nuevo = max(0, total - visto)
                    btn = t.get("btn_actividad")
                    if btn:
                        if nuevo > 0:
                            btn.config(
                                text=f"👁  Ver actividad ({nuevo})",
                                bg="#7c3aed", fg="white")
                        else:
                            btn.config(
                                text="👁  Ver actividad",
                                bg=PILL_AZUL_BG, fg=PILL_AZUL_TX)
                except Exception:
                    pass
            except tk.TclError:
                pass

    # -----------------------------------------------------------------
    #  AGREGAR / EDITAR / ELIMINAR PC
    # -----------------------------------------------------------------
    def _refrescar_combo_grupos(self):
        """Rellena el combo con los grupos existentes (para elegir o crear uno nuevo)."""
        comps = obtener_computadoras()
        grupos = sorted({c["grupo"] for c in comps}, key=str.lower)
        if getattr(self, "combo_grupo", None) is not None:
            self.combo_grupo["values"] = grupos
            if grupos and not self.combo_grupo.get():
                self.combo_grupo.set(grupos[0])

    def _ip_autoavanzar(self, event, idx):
        """Salta al siguiente cuadrito al llegar a 3 dígitos y limpia no-numéricos."""
        caja = self.cuadros_ip[idx]
        limpio = "".join(ch for ch in caja.get() if ch.isdigit())[:3]
        if limpio != caja.get():
            caja.delete(0, tk.END)
            caja.insert(0, limpio)
        if len(limpio) == 3 and idx < 3:
            self.cuadros_ip[idx + 1].focus_set()
        elif len(limpio) > 0 and len(limpio) < 3 and idx < 3 and len(caja.get()) >= 3:
            self.cuadros_ip[idx + 1].focus_set()

    def _leer_ip(self):
        """Junta los 4 cuadritos en una IP válida (o None si está incompleta)."""
        partes = [c.get().strip() for c in self.cuadros_ip]
        if not all(p.isdigit() and 0 <= int(p) <= 255 for p in partes):
            return None
        return ".".join(partes)

    def _limpiar_ip(self):
        for c in self.cuadros_ip:
            c.delete(0, tk.END)
        if self.cuadros_ip:
            self.cuadros_ip[0].focus_set()

    def _abrir_dialogo_agregar(self):
        """Ventana para agregar una PC: IP en 4 cuadritos + nombre + grupo."""
        if self._dlg_agregar is not None:
            try:
                self._dlg_agregar.lift()
                self._dlg_agregar.focus_force()
                return
            except Exception:
                pass

        top = tk.Toplevel(self)
        top.title("➕ Agregar computadora")
        titulo_oscuro(top)
        top.geometry("470x340")
        top.configure(bg=FONDO_APP)
        top.transient(self)
        top.grab_set()
        self._dlg_agregar = top
        top.protocol("WM_DELETE_WINDOW", self._cerrar_dialogo_agregar)

        tk.Label(top, text="➕  Nueva computadora",
                 font=("Segoe UI", 15, "bold"), bg=FONDO_APP, fg=TEXTO
                 ).pack(pady=(18, 2))
        tk.Label(top, text="La IP se escribe en 4 cuadritos (salta sola, sin puntos).",
                 font=("Segoe UI", 9), bg=FONDO_APP, fg=TEXTO_SUAVE).pack()

        # --- IP en 4 cuadritos ---
        marco_ip = tk.Frame(top, bg=FONDO_APP)
        marco_ip.pack(pady=16)
        tk.Label(marco_ip, text="IP", bg=FONDO_APP, fg=TEXTO,
                 font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 10))
        self.cuadros_ip = []
        for i in range(4):
            if i > 0:
                tk.Label(marco_ip, text=".", bg=FONDO_APP, fg=TEXTO,
                         font=("Segoe UI", 13, "bold")).pack(side="left")
            c = tk.Entry(marco_ip, width=4, justify="center",
                         font=("Segoe UI", 13), relief="solid", bd=1,
                         bg=TARJETA, fg=TEXTO, insertbackground=TEXTO)
            c.pack(side="left", padx=(4 if i else 0, 0), ipady=3)
            c.bind("<KeyRelease>", lambda e, idx=i: self._ip_autoavanzar(e, idx))
            self.cuadros_ip.append(c)

        # --- Nombre ---
        fila_nom = tk.Frame(top, bg=FONDO_APP)
        fila_nom.pack(fill="x", padx=40, pady=(4, 0))
        tk.Label(fila_nom, text="Nombre", bg=FONDO_APP, fg=TEXTO,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        self.entry_nombre = tk.Entry(fila_nom, font=("Segoe UI", 11),
                                     relief="solid", bd=1, bg=TARJETA,
                                     fg=TEXTO, insertbackground=TEXTO)
        self.entry_nombre.pack(fill="x", ipady=4, pady=(3, 0))
        self.entry_nombre.insert(0, "PC-")

        # --- Grupo ---
        fila_gru = tk.Frame(top, bg=FONDO_APP)
        fila_gru.pack(fill="x", padx=40, pady=(12, 0))
        tk.Label(fila_gru, text="Grupo / fila", bg=FONDO_APP, fg=TEXTO,
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        self.combo_grupo = ttk.Combobox(fila_gru, width=22, state="normal",
                                        font=("Segoe UI", 10))
        self.combo_grupo.pack(fill="x", pady=(3, 0))
        self._refrescar_combo_grupos()

        # --- Botones ---
        botones = tk.Frame(top, bg=FONDO_APP)
        botones.pack(pady=20)
        tk.Button(botones, text="➕ Agregar PC",
                  command=self._accion_agregar_pc_panel, bg=ACCENT, fg="white",
                  activebackground=ACCENT_HOV, activeforeground="white",
                  relief="flat", bd=0, padx=18, pady=7,
                  font=("Segoe UI", 10, "bold"), cursor="hand2"
                  ).pack(side="left", padx=(0, 10))
        tk.Button(botones, text="Cancelar", command=self._cerrar_dialogo_agregar,
                  bg=PILL_GRIS_BG, fg=PILL_GRIS_TX, activebackground="#475569",
                  activeforeground=PILL_GRIS_TX, relief="flat", bd=0, padx=16, pady=7,
                  font=("Segoe UI", 10), cursor="hand2").pack(side="left")

        self.cuadros_ip[0].focus_set()

    def _cerrar_dialogo_agregar(self):
        if self._dlg_agregar is not None:
            try:
                self._dlg_agregar.destroy()
            except Exception:
                pass
        self._dlg_agregar = None

    def _accion_agregar_pc_panel(self):
        """Agrega una PC desde el diálogo (IP + Nombre + Grupo)."""
        ip = self._leer_ip()
        nombre = self.entry_nombre.get().strip()
        grupo = self.combo_grupo.get().strip()
        padre = self._dlg_agregar or self

        if not ip:
            messagebox.showerror(
                "Error",
                "La IP está incompleta. Cada cuadrito debe tener un número (0-255).",
                parent=padre)
            return
        if not nombre or not grupo:
            messagebox.showerror("Error", "Nombre y Grupo son obligatorios.",
                                 parent=padre)
            return
        try:
            agregar_computadora(ip, nombre, grupo)
            self._limpiar_ip()
            self.entry_nombre.delete(0, tk.END)
            self.entry_nombre.insert(0, "PC-")
            self._refrescar_combo_grupos()
            self._actualizar_tarjetas()
            self._seleccionar_tarjeta(ip)
            self._cerrar_dialogo_agregar()
            messagebox.showinfo("Éxito",
                                f"'{nombre}' agregada al grupo '{grupo}'.")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar:\n{e}",
                                 parent=padre)

    def _accion_agregar_pc(self):
        """Compatibilidad: el menú «Archivo → Agregar PC» abre el diálogo."""
        self._abrir_dialogo_agregar()

    def _accion_editar_pc(self):
        """Pide una IP (o usa la seleccionada) y abre el diálogo de edición."""
        ip = self.ip_seleccionado
        if not ip or ip not in {c["ip"] for c in obtener_computadoras()}:
            ip = simpledialog.askstring(
                "Editar PC", "Ingrese la dirección IP de la computadora:",
                parent=self)
            if not ip:
                return
        if ip not in {c["ip"] for c in obtener_computadoras()}:
            messagebox.showerror("Error", f"No se encontró computadora con IP {ip}")
            return
        nombre = obtener_nombre_por_ip(ip)
        grupo = obtener_grupo_por_ip(ip)
        self._accion_editar_pc_dialog(ip, nombre, grupo)

    def _accion_editar_pc_dialog(self, ip_actual: str, nombre_actual: str,
                                 grupo_actual: str):
        top = tk.Toplevel(self)
        top.title("Editar Computadora")
        titulo_oscuro(top)
        top.geometry("420x260")
        top.configure(bg=FONDO_APP)
        top.transient(self)
        top.grab_set()

        tk.Label(top, text="✏️  Editar computadora", font=("Segoe UI", 13, "bold"),
                 bg=FONDO_APP, fg=TEXTO).pack(pady=(16, 12))

        marco = tk.Frame(top, bg=FONDO_APP)
        marco.pack(fill="x", padx=34)

        def campo(etiqueta, valor):
            tk.Label(marco, text=etiqueta, bg=FONDO_APP, fg=TEXTO,
                     font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            e = tk.Entry(marco, font=("Segoe UI", 10), relief="solid", bd=1,
                         bg=TARJETA, fg=TEXTO, insertbackground=TEXTO)
            e.pack(fill="x", ipady=4, pady=(2, 8))
            e.insert(0, valor)
            return e

        entry_nombre = campo("Nombre:", nombre_actual)
        entry_ip = campo("IP:", ip_actual)
        entry_grupo = campo("Grupo:", grupo_actual)

        def guardar_cambios():
            nuevo_nombre = entry_nombre.get().strip()
            nueva_ip = entry_ip.get().strip()
            nuevo_grupo = entry_grupo.get().strip()
            if not nuevo_nombre:
                messagebox.showerror("Error", "El nombre es obligatorio.",
                                     parent=top)
                return
            try:
                editar_computadora(ip_actual,
                                   nueva_ip if nueva_ip else ip_actual,
                                   nuevo_nombre, nuevo_grupo)
                self._actualizar_tarjetas()
                top.destroy()
                messagebox.showinfo("Éxito", "Computadora actualizada.")
            except Exception as e:
                messagebox.showerror("Error", f"Error al actualizar:\n{e}",
                                     parent=top)

        botones = tk.Frame(top, bg=FONDO_APP)
        botones.pack(pady=16)
        tk.Button(botones, text="💾 Guardar", command=guardar_cambios, bg=ACCENT,
                  fg="white", activebackground=ACCENT_HOV, activeforeground="white",
                  relief="flat", bd=0, padx=16, pady=6,
                  font=("Segoe UI", 10, "bold"), cursor="hand2"
                  ).pack(side="left", padx=(0, 10))
        tk.Button(botones, text="Cancelar", command=top.destroy,
                  bg=PILL_GRIS_BG, fg=PILL_GRIS_TX,
                  activebackground="#475569", activeforeground=PILL_GRIS_TX,
                  relief="flat", bd=0, padx=14, pady=6,
                  font=("Segoe UI", 10), cursor="hand2").pack(side="left")

    def _accion_eliminar_pc(self):
        selected = self._obtener_ip_seleccionada_en_foco()
        if not selected:
            messagebox.showwarning("Advertencia",
                                   "Selecciona primero una computadora "
                                   "(clic en su tarjeta).")
            return
        self._confirmar_eliminar_pc(selected)

    def _confirmar_eliminar_pc(self, ip: str):
        nombre = obtener_nombre_por_ip(ip)
        resp = messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Realmente deseas eliminar la computadora '{nombre}' ({ip}) "
            "y todo su historial de actividad?",
            icon="warning")
        if resp:
            try:
                eliminar_computadora(ip)
                if self.ip_seleccionado == ip:
                    self.ip_seleccionado = None
                self._actualizar_tarjetas()
                messagebox.showinfo("Hecho", f"Computadora '{nombre}' eliminada.")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo eliminar:\n{e}")

    def _obtener_ip_seleccionada_en_foco(self):
        # IP de la última tarjeta pulsada
        return getattr(self, "ip_seleccionado", None)

    def _on_tarjeta_click(self, event, ip):
        """Guarda la IP de la tarjeta que el usuario ha pulsado."""
        self.ip_seleccionado = ip

    def _registrar_actividad_ventana(self, ip: str, nombre: str):
        """Abre directamente el formulario para registrar una actividad."""
        self._nueva_actividad_form(ip, nombre)

    # -----------------------------------------------------------------
    #  MENÚ CONTEXTUAL (clic derecho en la tarjeta)
    # -----------------------------------------------------------------
    def _crear_menu_contextual(self):
        m = tk.Menu(self, tearoff=0, font=("Segoe UI", 9))
        m.add_command(label="👁  Ver actividad",
                      command=lambda: self._ctx_ejecutar("actividad"))
        m.add_command(label="✍  Registrar actividad",
                      command=lambda: self._ctx_ejecutar("registrar"))
        m.add_separator()
        m.add_command(label="🖥  Ver pantalla",
                      command=lambda: self._ctx_ejecutar("pantalla"))
        m.add_command(label="🔒  Bloquear PC",
                      command=lambda: self._ctx_ejecutar("bloquear"))
        m.add_command(label="⏻  Apagar PC",
                      command=lambda: self._ctx_ejecutar("apagar"))
        m.add_command(label="🔄  Reiniciar PC",
                      command=lambda: self._ctx_ejecutar("reiniciar"))
        m.add_separator()
        m.add_command(label="✏️  Editar PC",
                      command=lambda: self._ctx_ejecutar("editar"))
        m.add_command(label="📄  Informe PDF",
                      command=lambda: self._ctx_ejecutar("pdf"))
        m.add_separator()
        m.add_command(label="🗑  Eliminar PC",
                      command=lambda: self._ctx_ejecutar("eliminar"))
        self.menu_contexto = m

    def _menu_contextual(self, event, ip):
        comp = (self._tarjetas.get(ip) or {}).get("comp")
        if not comp:
            return
        self._ctx_comp = comp
        self.ip_seleccionado = ip
        self._seleccionar_tarjeta(ip)
        try:
            self.menu_contexto.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                self.menu_contexto.grab_release()
            except Exception:
                pass

    def _menu_desde_boton(self, ip, boton):
        """Abre el menú contextual desde el botón «⋯» de la tarjeta."""
        comp = (self._tarjetas.get(ip) or {}).get("comp")
        if comp is None:
            return
        self._ctx_comp = comp
        self.ip_seleccionado = ip
        self._seleccionar_tarjeta(ip)
        x = boton.winfo_rootx()
        y = boton.winfo_rooty() + boton.winfo_height() + 2
        try:
            self.menu_contexto.tk_popup(x, y)
        finally:
            try:
                self.menu_contexto.grab_release()
            except Exception:
                pass

    def _ficha_pc(self, comp):
        """Ficha mínima para control remoto (ver pantalla / bloquear...)."""
        return {"ip": comp["ip"],
                "ip_retorno": comp.get("ip_retorno", ""),
                "nombre": comp["nombre"],
                "grupo": comp.get("grupo", "-")}

    def _ctx_ejecutar(self, accion):
        comp = self._ctx_comp
        if not comp:
            return
        ip, nombre = comp["ip"], comp["nombre"]

        if accion == "actividad":
            self._ver_actividad_ventana(ip, nombre)
        elif accion == "registrar":
            self._registrar_actividad_ventana(ip, nombre)
        elif accion == "pantalla":
            self._ver_pantalla(self._ficha_pc(comp))
        elif accion in ("bloquear", "apagar", "reiniciar"):
            self._ordenar_pc(self._ficha_pc(comp), accion)
        elif accion == "editar":
            self._accion_editar_pc_dialog(ip, nombre,
                                          comp.get("grupo", "Sin grupo"))
        elif accion == "pdf":
            self.ip_seleccionado = ip
            self._exportar_pdf()
        elif accion == "eliminar":
            self._confirmar_eliminar_pc(ip)

    # -----------------------------------------------------------------
    #  MIS IPs (para los alumnos)
    # -----------------------------------------------------------------
    def _mostrar_ips(self):
        """Pestaña con las IPs de esta PC para dárselas a los alumnos.

        Si hay Tailscale instalado, la IP 100.x funciona desde
        cualquier red del mundo (el alumno solo la copia en su agente).
        """
        self.ventana_ips = self._pestana("ips", "📋  Mis IPs",
                                         self._construir_ips)

    def _construir_ips(self, ventana):
        tk.Label(
            ventana,
            text="📡 Estas son las IPs de esta PC",
            font=("Segoe UI", 13, "bold"), bg=FONDO_APP, fg="#93c5fd",
        ).pack(pady=(14, 2))
        tk.Label(
            ventana,
            text="Cada alumno pone una de estas IPs en su agente (4 cuadritos).",
            font=("Segoe UI", 9), bg=FONDO_APP, fg=TEXTO_SUAVE,
        ).pack()

        marco = tk.Frame(ventana, bg=FONDO_APP)
        marco.pack(fill="both", expand=True, padx=14, pady=10)

        columnas = ("interfaz", "ip", "nota")
        tree = ttk.Treeview(marco, columns=columnas, show="headings", height=7)
        tree.heading("interfaz", text="Conexión")
        tree.column("interfaz", width=110, anchor="w")
        tree.heading("ip", text="IP")
        tree.column("ip", width=140, anchor="center")
        tree.heading("nota", text="Para qué sirve")
        tree.column("nota", width=290, anchor="w")
        barra = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=barra.set)
        tree.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        tree.tag_configure("vpn", background=VERDE_CLARO)

        hay_vpn = False
        for nic, ip, nota in obtener_ips():
            es_vpn = ip.startswith("100.")
            hay_vpn = hay_vpn or es_vpn
            tree.insert("", "end", values=(nic, ip, nota or "-"),
                        tags=("vpn",) if es_vpn else ())

        if hay_vpn:
            texto = ("✅ Hay VPN (Tailscale): con la IP 100.x los alumnos "
                     "conectan desde CUALQUIER red (incluso de casa).")
            color = VERDE_TXT
        else:
            texto = ("ℹ️ Sin VPN: solo funcionan PCs de la misma red. "
                     "Para cualquier red, instala Tailscale (ver instrucciones §2.3).")
            color = TEXTO_SUAVE
        tk.Label(ventana, text=texto, font=("Segoe UI", 9), bg=FONDO_APP,
                 fg=color, wraplength=540, justify="left").pack(padx=14, anchor="w")

        def copiar():
            sel = tree.selection()
            if not sel:
                messagebox.showinfo("Copiar", "Pulsa antes una IP de la lista.",
                                    parent=ventana)
                return
            ip = tree.item(sel[0], "values")[1]
            ventana.clipboard_clear()
            ventana.clipboard_append(ip)
            lbl_copia.config(text=f"IP {ip} copiada ✔")

        pie = tk.Frame(ventana, bg=FONDO_APP)
        pie.pack(fill="x", padx=14, pady=(4, 12))
        tk.Button(pie, text="📋 Copiar IP seleccionada", command=copiar,
                  bg=ACCENT, fg="white", activebackground=ACCENT_HOV,
                  activeforeground="white", relief="flat", bd=0, padx=12,
                  pady=6, font=("Segoe UI", 9, "bold"), cursor="hand2"
                  ).pack(side="left")
        lbl_copia = tk.Label(pie, text="", font=("Segoe UI", 9), bg=FONDO_APP,
                             fg=VERDE_TXT)
        lbl_copia.pack(side="left", padx=10)

    # -----------------------------------------------------------------
    #  MONITOR EN VIVO
    # -----------------------------------------------------------------
    def _monitor_en_vivo(self):
        """Pestaña con lo que está haciendo CADA PC ahora mismo.

        Se actualiza sola cada 2 segundos leyendo datos.json
        (el agente manda un avance de su ventana cada pocos segundos).
        """
        self.ventana_monitor = self._pestana(
            "monitor", "📡  Monitor en vivo", self._construir_monitor)

    def _construir_monitor(self, ventana):
        # --- Cabecera ---
        cab = tk.Frame(ventana, bg=HEADER, height=48)
        cab.pack(fill="x")
        cab.pack_propagate(False)
        tk.Label(cab, text="📡  MONITOR EN VIVO",
                 font=("Segoe UI", 13, "bold"), bg=HEADER, fg="white"
                 ).pack(side="left", padx=14)
        lbl_reloj = tk.Label(cab, text="", font=("Segoe UI", 9),
                             bg=HEADER, fg="#93c5fd")
        lbl_reloj.pack(side="right", padx=14)

        # --- Barra de CONTROL REMOTO (sobre la fila seleccionada) ---
        # El agente del alumno escucha en el puerto 5051 y solo obedece
        # con la contraseña del agente. Se monta ANTES que la tabla para
        # que nunca se recorte abajo.
        mapa_filas = {}          # id de fila -> datos de la PC
        self._mapa_monitor = mapa_filas

        ctrl = tk.Frame(ventana, bg=FONDO_APP)
        ctrl.pack(fill="x", padx=10, pady=(8, 0))
        tk.Label(ctrl, text="Control remoto (elige una PC):",
                 font=("Segoe UI", 9, "bold"), bg=FONDO_APP, fg="#93c5fd"
                 ).pack(side="left")
        for texto, cmd in (("🖥 Ver pantalla", "pantalla"),
                           ("🔒 Bloquear", "bloquear"),
                           ("⏻ Apagar", "apagar"),
                           ("🔄 Reiniciar", "reiniciar")):
            ttk.Button(ctrl, text=texto,
                       command=lambda c=cmd: self._ctrl_monitor(c)
                       ).pack(side="left", padx=(8 if texto.startswith("🖥") else 4, 0))

        tk.Label(
            ventana,
            text="Se actualiza cada 2 segundos    ·    "
                 "🟢 en línea (envió señal hace menos de 2 min)    ·    "
                 "🔴 sin conexión    ·    "
                 "Las órdenes de control piden la contraseña del agente",
            font=("Segoe UI", 8), bg=FONDO_APP, fg=TEXTO_SUAVE
        ).pack(fill="x", padx=10, pady=(4, 0))

        # --- Tabla ---
        marco = tk.Frame(ventana, bg=FONDO_APP)
        marco.pack(fill="both", expand=True, padx=10, pady=(4, 8))

        columnas = ("pc", "ip", "grupo", "estado", "ahora", "desde", "visto")
        tree = ttk.Treeview(marco, columns=columnas, show="headings", height=18)
        defs = [
            ("pc",     "Computadora",            150, "w"),
            ("ip",     "IP",                     115, "center"),
            ("grupo",  "Grupo",                  115, "w"),
            ("estado", "Estado",                 110, "center"),
            ("ahora",  "Qué tiene abierto AHORA", 240, "w"),
            ("desde",  "Lleva",                   75, "center"),
            ("visto",  "Última señal",            95, "center"),
        ]
        for col, titulo, ancho, alin in defs:
            tree.heading(col, text=titulo)
            tree.column(col, width=ancho, anchor=alin)

        barra = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=barra.set)
        tree.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        tree.tag_configure("online", background=VERDE_CLARO)
        tree.tag_configure("offline", background="#3b1515")
        self._monitor_tree = tree

        def refrescar():
            try:
                if not ventana.winfo_exists():
                    return
                if not ventana.winfo_viewable():
                    # pestaña oculta: no gastamos CPU (vuelve en 2 s)
                    ventana.after(2000, refrescar)
                    return
                # conservar la fila seleccionada entre refrescos
                sel = tree.selection()
                sel_ip = tree.item(sel[0], "values")[1] if sel else None
                tree.delete(*tree.get_children())
                mapa_filas.clear()
                filas = obtener_en_vivo()
                n_online = 0
                for f in filas:
                    if f["en_linea"]:
                        n_online += 1
                    if f["ventana"]:
                        ahora_txt, lleva = f["ventana"], formatear_hace(f["desde"])
                    elif f["en_linea"]:
                        ahora_txt, lleva = "… detectando", "-"
                    else:
                        ahora_txt, lleva = "—", "-"
                    iid = tree.insert("", "end", values=(
                        f["nombre"], f["ip"], f["grupo"],
                        "🟢 En línea" if f["en_linea"] else "🔴 Sin conexión",
                        ahora_txt, lleva, formatear_hace(f["hace"]),
                    ), tags=("online" if f["en_linea"] else "offline",))
                    mapa_filas[iid] = f
                if sel_ip:
                    for iid, f in mapa_filas.items():
                        if f["ip"] == sel_ip:
                            tree.selection_set(iid)
                            break
                lbl_reloj.config(
                    text=f"{n_online} en línea de {len(filas)}   ·   "
                         f"{time.strftime('%H:%M:%S')}")
                ventana.after(2000, refrescar)
            except tk.TclError:
                pass          # la ventana se cerró

        refrescar()

    # -----------------------------------------------------------------
    #  CONTROL REMOTO DEL ALUMNO (puerto 5051 del agente)
    # -----------------------------------------------------------------
    def _comando_agente(self, ip, comando, timeout=8):
        """Envía una orden al agente de la PC del alumno.

        Todas las órdenes llevan la contraseña del agente (se pide una
        vez y se recuerda mientras dure la sesión).
        Devuelve el dict con {"ok": ...} o None si se canceló.
        """
        clave = getattr(self, "_clave_agente", None)
        if clave is None:
            clave = simpledialog.askstring(
                "Contraseña del agente",
                "Contraseña del agente del alumno\n"
                "(necesaria para controlar sus PC):",
                show="*", parent=self)
            if clave is None:
                return None
            self._clave_agente = clave

        cuerpo = json.dumps({"comando": comando, "clave": clave}).encode("utf-8")
        req = urllib.request.Request(
            f"http://{ip}:5051/comando", data=cuerpo,
            headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
            return json.loads(resp.read().decode("utf-8"))
        except urllib.request.HTTPError as e:
            try:
                datos = json.loads(e.read().decode("utf-8"))
            except Exception:
                datos = {"ok": False, "error": f"HTTP {e.code}"}
            if e.code == 403:
                self._clave_agente = None    # contraseña mala: volver a pedir
            return datos
        except Exception as e:
            return {"ok": False, "error": str(e) or e.__class__.__name__}

    def _ctrl_monitor(self, comando):
        """Botón de control remoto del monitor (pantalla/bloquear/apagar...)."""
        tree = getattr(self, "_monitor_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        sel = tree.selection()
        if not sel:
            messagebox.showinfo(
                "Control remoto",
                "Selecciona primero una PC de la lista (pulsa en una fila).",
                parent=tree)
            return
        f = (getattr(self, "_mapa_monitor", {}) or {}).get(sel[0])
        if not f:
            return
        if comando == "pantalla":
            self._ver_pantalla(f)
            return
        self._ordenar_pc(f, comando)

    def _ordenar_pc(self, f, comando, parent=None):
        """Pide confirmación y envía una orden (bloquear/apagar/reiniciar)."""
        ip = f.get("ip_retorno") or f["ip"]
        nombre = f["nombre"]
        padre = parent or self

        avisos = {
            "bloquear": (f"¿Bloquear la PC {nombre}?\n\n"
                         "Se quedará en la pantalla de bloqueo "
                         "(como pulsar Win+L).",
                         "Confirmar bloqueo"),
            "apagar": (f"¿APAGAR la PC {nombre}?\n\n"
                       "Se apagará en 15 segundos.",
                       "Confirmar apagado"),
            "reiniciar": (f"¿REINICIAR la PC {nombre}?\n\n"
                          "Se reiniciará en 15 segundos.",
                          "Confirmar reinicio"),
        }
        texto, titulo = avisos.get(comando, ("¿Ejecutar?", "Confirmar"))
        if not messagebox.askyesno(titulo, texto, parent=padre, icon="warning"):
            return

        res = self._comando_agente(ip, comando, timeout=10)
        if res is None:
            return
        if res.get("ok"):
            messagebox.showinfo("Control remoto",
                                res.get("mensaje", "Orden enviada ✔"),
                                parent=padre)
        else:
            messagebox.showerror(
                "Control remoto",
                f"No se pudo {comando}:\n{res.get('error', 'sin respuesta')}",
                parent=padre)

    def _ver_pantalla(self, f):
        """Pestaña con la PANTALLA del alumno, actualizada sola."""
        ip = f.get("ip_retorno") or f["ip"]
        nombre = f["nombre"]

        # (Re)construir el contenido de la pestaña para esta PC
        win = self._tabs.get("pantalla")
        if win is None:
            win = tk.Frame(self.notebook, bg="#111")
            self.notebook.add(win, text="🖥  Pantalla")
            self._tabs["pantalla"] = win
        else:
            for w in win.winfo_children():     # para el bucle anterior
                w.destroy()
        self.ventana_pantalla = win
        try:
            self.notebook.tab(win, text=f"🖥  {nombre}")
            self.notebook.select(win)
        except tk.TclError:
            pass

        lbl_img = tk.Label(win, bg="#111")
        lbl_img.pack(fill="both", expand=True, padx=4, pady=4)
        lbl_estado = tk.Label(win, text="Pidiendo pantalla...",
                              font=("Segoe UI", 9), bg="#111", fg="#9f9")
        lbl_estado.pack(pady=(0, 4))

        def bucle():
            if not win.winfo_exists() or not lbl_estado.winfo_exists():
                return          # se cambió de PC o se cerró la pestaña
            if not win.winfo_viewable():
                win.after(2000, bucle)     # pestaña oculta: esperamos
                return
            res = self._comando_agente(ip, "pantalla", timeout=12)
            if not win.winfo_exists() or not lbl_estado.winfo_exists():
                return
            if res and res.get("ok"):
                try:
                    import base64
                    import io
                    from PIL import Image, ImageTk
                    img = Image.open(io.BytesIO(
                        base64.b64decode(res["imagen"])))
                    foto = ImageTk.PhotoImage(img)
                    lbl_img.config(image=foto)
                    lbl_img.image = foto        # guardar referencia
                    lbl_estado.config(
                        text=f"Actualizado {time.strftime('%H:%M:%S')}"
                             f"   ·   se refresca cada 2 s")
                except Exception as e:
                    lbl_estado.config(text=f"Error al leer la imagen: {e}")
                    win.after(3000, bucle)
                    return
            else:
                err = (res or {}).get("error", "sin respuesta del agente")
                lbl_estado.config(text=f"Error: {err}")
                if "Contraseña" in err:
                    return          # contraseña mala: se detiene (vuelve a pedirla)
            win.after(2000, bucle)

        bucle()

    # -----------------------------------------------------------------
    #  VENTANA DE ACTIVIDAD DE UNA PC
    # -----------------------------------------------------------------
    def _ver_actividad_ventana(self, ip: str, nombre: str):
        """Pestaña con el historial de actividad de una PC."""
        ventana = self._pestana("actividad", "📜  Actividad")
        for w in ventana.winfo_children():      # limpiar (cambia de PC)
            w.destroy()
        self._actividad_ip = ip
        self.ventana_actividad_abierta = {ip: ventana}
        # Resetear contador de actividades nuevas para esta IP
        self._actividad_visto[ip] = len(obtener_actividad(ip))
        btn = self._tarjetas.get(ip, {}).get("btn_actividad")
        if btn:
            btn.config(text="👁  Ver actividad", bg=PILL_AZUL_BG, fg=PILL_AZUL_TX)
        try:
            self.notebook.tab(ventana, text=f"📜  {nombre}")
        except tk.TclError:
            pass

        # Frame superior: info
        info = tk.Frame(ventana, bg=FONDO_APP, pady=8)
        info.pack(fill="x", padx=10)
        tk.Label(info, text=f"PC: {nombre} ({ip})",
                 font=("Segoe UI", 12, "bold"), bg=FONDO_APP, fg="#93c5fd"
                 ).pack(side="left")
        grupo = obtener_grupo_por_ip(ip)
        tk.Label(info, text=f"Grupo: {grupo}", font=("Segoe UI", 9),
                 bg=FONDO_APP, fg=TEXTO_SUAVE).pack(side="right")
        tk.Label(info, text=f"Total registros: {len(obtener_actividad(ip))}",
                 font=("Segoe UI", 9), bg=FONDO_APP, fg=TEXTO_SUAVE
                 ).pack(side="right", padx=(0, 14))

        # Resumen de tiempo (se actualiza con "Refrescar")
        lbl_resumen = tk.Label(
            ventana, text="", font=("Segoe UI", 10, "bold"),
            bg="#172554", fg="#93c5fd", anchor="w", padx=12, pady=5)
        lbl_resumen.pack(fill="x", padx=10, pady=(0, 6))

        # Barra de botones ANTES de la tabla: así nunca se recorta abajo
        # (si va después, con la ventana pequeña se sale del todo).
        btn_frame = tk.Frame(ventana, bg=FONDO_APP)
        btn_frame.pack(fill="x", padx=10, pady=(0, 5))

        # Treeview con barra de desplazamiento
        marco_tree = tk.Frame(ventana, bg=FONDO_APP)
        marco_tree.pack(fill="both", expand=True, padx=10, pady=5)

        columnas = ("fecha", "aplicacion", "pagina", "duracion", "notas")
        tree = ttk.Treeview(marco_tree, columns=columnas, show="headings",
                            height=15)
        tree.heading("fecha", text="Fecha y hora")
        tree.heading("aplicacion", text="Aplicación")
        tree.heading("pagina", text="Página web")
        tree.heading("duracion", text="Tiempo")
        tree.heading("notas", text="Notas")
        tree.column("fecha", width=140, anchor="center")
        tree.column("aplicacion", width=150, anchor="w")
        tree.column("pagina", width=175, anchor="w")
        tree.column("duracion", width=105, anchor="center")
        tree.column("notas", width=180, anchor="w")

        barra = ttk.Scrollbar(marco_tree, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=barra.set)
        tree.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        def _fila(act):
            """Fila de la tabla con el tiempo ya legible (ej: '1 min 30 s')."""
            texto = formatear_tiempo(obtener_segundos(act))
            if act.get("en_curso"):
                texto = "⏳ " + texto
            return (act["fecha"], act["aplicacion"], act["pagina"],
                    texto, act.get("notas", "-"))

        def poblar():
            """(Re)carga la tabla y el resumen de tiempo."""
            tree.delete(*tree.get_children())
            acts = obtener_actividad(ip)
            total = 0
            for act in acts:
                tree.insert("", "end", values=_fila(act))
                total += obtener_segundos(act)
            if acts:
                promedio = total // len(acts)
                lbl_resumen.config(
                    text=f"  {len(acts)} registros   ·   "
                         f"Tiempo total: {formatear_tiempo(total)}   ·   "
                         f"Promedio por sesión: {formatear_tiempo(promedio)}")
            else:
                lbl_resumen.config(text="  Sin registros de actividad todavía")

        poblar()

        def refrescar_tree():
            """Vuelve a leer el JSON (para ver lo que manda el agente)."""
            poblar()

        # Botones inferiores (el marco ya está creado arriba)
        tk.Button(
            btn_frame, text="🔄 Refrescar",
            command=refrescar_tree,
            bg=VERDE_CLARO, fg=VERDE_TXT, font=("Segoe UI", 9), cursor="hand2",
            relief="flat", bd=0, padx=10, pady=4
        ).pack(side="left", padx=5)

        tk.Button(
            btn_frame, text="Registrar nueva actividad",
            command=lambda: self._nueva_actividad_form(ip, nombre, ventana, tree),
            bg=PILL_AZUL_BG, fg=PILL_AZUL_TX, font=("Segoe UI", 9), cursor="hand2",
            relief="flat", bd=0, padx=10, pady=4
        ).pack(side="left", padx=5)

        tk.Button(
            btn_frame, text="Eliminar selección",
            command=lambda: self._eliminar_actividad_seleccionada(tree, ip, ventana),
            bg=PILL_ROJO_BG, fg=PILL_ROJO_TX, font=("Segoe UI", 9), cursor="hand2",
            relief="flat", bd=0, padx=10, pady=4
        ).pack(side="left", padx=5)

        tk.Button(
            btn_frame, text="Generar informe (texto)",
            command=lambda: self._mostrar_informe_texto(ip, ventana),
            bg=PILL_AZUL_BG, fg=PILL_AZUL_TX, font=("Segoe UI", 9), cursor="hand2",
            relief="flat", bd=0, padx=10, pady=4
        ).pack(side="left", padx=5)

        tk.Button(
            btn_frame, text="Exportar a PDF",
            command=lambda: self._exportar_pdf_ventana(ip, ventana),
            bg=PILL_AZUL_BG, fg=PILL_AZUL_TX, font=("Segoe UI", 9), cursor="hand2",
            relief="flat", bd=0, padx=10, pady=4
        ).pack(side="left", padx=5)

        tk.Button(
            btn_frame, text="Volver a PCs",
            command=self._volver_a_pcs,
            bg=PILL_GRIS_BG, fg=PILL_GRIS_TX, font=("Segoe UI", 9), cursor="hand2",
            relief="flat", bd=0, padx=12, pady=4
        ).pack(side="right", padx=5)

    def _volver_a_pcs(self):
        """Regresa a la pestaña principal."""
        try:
            self.notebook.select(self._tabs["pcs"])
        except tk.TclError:
            pass

    def _nueva_actividad_form(self, ip: str, nombre: str, ventana_padre=None,
                              tree=None):
        """Formulario para registrar una nueva actividad (siempre emergente)."""
        win = tk.Toplevel(self)
        win.title("Nueva actividad")
        titulo_oscuro(win)
        win.geometry("400x280")
        win.configure(bg=FONDO_APP)
        win.transient(self)
        win.grab_set()

        ttk.Label(win, text="Aplicación:").pack(pady=(15, 0))
        entry_app = ttk.Entry(win, width=30)
        entry_app.pack(pady=5)

        ttk.Label(win, text="Página web:").pack(pady=(10, 0))
        entry_pagina = ttk.Entry(win, width=30)
        entry_pagina.pack(pady=5)

        ttk.Label(win, text="Duración estimada (minutos):").pack(pady=(10, 0))
        entry_dur = ttk.Entry(win, width=30)
        entry_dur.insert(0, "0")
        entry_dur.pack(pady=5)

        ttk.Label(win, text="Notas (opcional):").pack(pady=(10, 0))
        text_notas = tk.Text(win, width=30, height=3, bg=TARJETA, fg=TEXTO,
                             insertbackground=TEXTO, relief="solid", bd=1,
                             highlightbackground=BORDE)
        text_notas.pack(pady=5)

        def guardar():
            app = entry_app.get().strip()
            pagina = entry_pagina.get().strip()
            try:
                dur = int(entry_dur.get().strip())
            except ValueError:
                dur = 0
            notas = text_notas.get("1.0", "end-1c").strip()

            if not app or not pagina:
                messagebox.showerror("Error",
                                     "Aplicación y página son obligatorias.",
                                     parent=win)
                return
            try:
                registrar_actividad(ip, app, pagina, dur, notas)
                messagebox.showinfo("Éxito", "Actividad registrada.", parent=win)
                if tree:
                    from datetime import datetime
                    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    tree.insert("", "end", values=(ahora, app, pagina, dur, notas))
                win.destroy()
                # Refrescar ventana de actividad principal si existe
                if ip in self.ventana_actividad_abierta:
                    self.ventana_actividad_abierta[ip].destroy()
                    self._ver_actividad_ventana(ip, nombre)
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo guardar:\n{e}",
                                     parent=win)

        ttk.Button(win, text="Guardar", command=guardar).pack(pady=15)
        ttk.Button(win, text="Cancelar", command=win.destroy).pack()

    def _eliminar_actividad_seleccionada(self, tree, ip, ventana):
        seleccion = tree.selection()
        if not seleccion:
            messagebox.showwarning("Advertencia",
                                   "Selecciona una fila para eliminar.")
            return
        if messagebox.askyesno("Confirmar",
                               "¿Eliminar la(s) actividad(es) seleccionada(s)?"):
            for item in seleccion:
                act_id = tree.item(item)["values"][0]
                # El id es la fecha string; eliminamos por fecha exacta
                eliminar_actividad(ip, str(act_id))
                tree.delete(item)

    # -----------------------------------------------------------------
    #  Informes (TODO en una pestaña: ver + copiar + TXT + PDF)
    # -----------------------------------------------------------------
    def _mostrar_informe_texto(self, ip, ventana_actual=None):
        """Muestra el informe de una PC en la pestaña de Informes."""
        self._pestana("informes", "📄  Informes", self._construir_informes)
        self._informe_mostrar(ip)

    def _mostrar_informe_pc(self):
        ip = simpledialog.askstring(
            "Informe por PC",
            "Ingrese la dirección IP de la computadora:", parent=self)
        if not ip:
            return
        self._mostrar_informe_texto(ip)

    def _mostrar_informe_general(self):
        """Abre la pestaña de Informes (empieza por el general)."""
        self._pestana("informes", "📄  Informes", self._construir_informes)
        self._informe_mostrar(None)

    def _construir_informes(self, win):
        barra = tk.Frame(win, bg=FONDO_APP)
        barra.pack(fill="x", padx=14, pady=(14, 8))

        tk.Label(barra, text="Informe de:", bg=FONDO_APP, fg=TEXTO,
                 font=("Segoe UI", 10, "bold")).pack(side="left")

        self.combo_informe = ttk.Combobox(barra, width=32, state="readonly",
                                          font=("Segoe UI", 10))
        self.combo_informe.pack(side="left", padx=(8, 14))
        self.combo_informe.bind("<<ComboboxSelected>>",
                                self._informe_desde_combo)

        for texto, comando, bg, fg in (
            ("🔄 Ver", self._informe_desde_combo, PILL_AZUL_BG, PILL_AZUL_TX),
            ("📋 Copiar", self._informe_copiar, PILL_GRIS_BG, PILL_GRIS_TX),
            ("💾 TXT", self._exportar_txt, PILL_GRIS_BG, PILL_GRIS_TX),
            ("📑 PDF", self._exportar_pdf, PILL_AZUL_BG, PILL_AZUL_TX),
        ):
            tk.Button(barra, text=texto, command=comando, bg=bg, fg=fg,
                      activebackground="#475569", activeforeground=fg,
                      relief="flat", bd=0, padx=11, pady=5,
                      font=("Segoe UI", 9, "bold"), cursor="hand2"
                      ).pack(side="left", padx=(0, 6))

        tk.Label(barra, text="Se genera desde datos.json al momento",
                 bg=FONDO_APP, fg=TEXTO_SUAVE, font=("Segoe UI", 8)
                 ).pack(side="right")

        self.text_informe = tk.Text(win, bg="#0a1120", fg=TEXTO,
                                    insertbackground=TEXTO,
                                    selectbackground=ACCENT,
                                    selectforeground="white",
                                    font=("Consolas", 9), relief="solid",
                                    bd=1, padx=12, pady=10)
        self.text_informe.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        self.text_informe.config(state="disabled")
        self._informe_ip_actual = None
        self._refrescar_combo_informe()

    def _refrescar_combo_informe(self):
        """Rellena el combo: General + todas las PCs."""
        if getattr(self, "combo_informe", None) is None:
            return
        comps = obtener_computadoras()
        self._informe_opciones = [("General (todas las PCs)", None)]
        for c in comps:
            self._informe_opciones.append(
                (f"{c['nombre']} ({c['ip']})", c["ip"]))
        self.combo_informe["values"] = [o[0] for o in self._informe_opciones]
        actual = getattr(self, "_informe_ip_actual", None)
        for i, (_, ip) in enumerate(self._informe_opciones):
            if ip == actual:
                self.combo_informe.current(i)
                return
        self.combo_informe.current(0)

    def _informe_desde_combo(self, event=None):
        i = self.combo_informe.current()
        opciones = getattr(self, "_informe_opciones", [("", None)])
        if 0 <= i < len(opciones):
            self._informe_mostrar(opciones[i][1])

    def _informe_copiar(self):
        if getattr(self, "text_informe", None) is None:
            return
        self._copiar_texto(self.text_informe)

    def _informe_mostrar(self, ip):
        """Escribe el informe (ip=None -> general) en la pestaña."""
        if getattr(self, "text_informe", None) is None:
            return
        try:
            informe = generar_texto_informe(ip)
        except Exception as e:
            messagebox.showerror("Error",
                                 f"No se pudo generar el informe:\n{e}")
            return
        t = self.text_informe
        t.config(state="normal")
        t.delete("1.0", "end")
        t.insert("1.0", informe)
        t.config(state="disabled")
        self._informe_ip_actual = ip
        self._refrescar_combo_informe()
        try:
            t.see("1.0")
        except tk.TclError:
            pass

    def _ip_para_informe(self):
        """IP del informe visible (o la PC seleccionada en las tarjetas)."""
        if getattr(self, "text_informe", None) is not None:
            return getattr(self, "_informe_ip_actual", None)
        return getattr(self, "ip_seleccionado", None)

    def _copiar_texto(self, text_widget):
        texto = text_widget.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(texto)
        try:
            self.update()
        except Exception:
            pass

    def _exportar_txt(self):
        archivo = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Archivo de texto", "*.txt"),
                       ("Todos los archivos", "*.*")],
            title="Guardar informe como",
        )
        if not archivo:
            return
        try:
            contenido = generar_texto_informe(self._ip_para_informe())
            with open(archivo, "w", encoding="utf-8") as f:
                f.write(contenido)
            messagebox.showinfo("Éxito", f"Informe guardado en:\n{archivo}")
        except Exception as e:
            messagebox.showerror("Error",
                                 f"No se pudo guardar el archivo:\n{e}")

    def _exportar_pdf(self):
        """Exporta a PDF el informe que se está viendo en la pestaña."""
        ip = self._ip_para_informe()
        try:
            pdf_bytes = generar_pdf_desde_json(ip)
            ruta = filedialog.asksaveasfilename(
                defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
                title="Guardar informe PDF"
            )
            if ruta:
                with open(ruta, "wb") as f:
                    f.write(pdf_bytes)
                messagebox.showinfo("Éxito", f"PDF guardado en:\n{ruta}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo generar PDF:\n{e}")

    def _exportar_pdf_ventana(self, ip, ventana_actual=None):
        """Exporta a PDF la PC indicada (botón de la pestaña Actividad)."""
        try:
            pdf_bytes = generar_pdf_desde_json(ip)
            ruta = filedialog.asksaveasfilename(
                defaultextension=".pdf",
                filetypes=[("PDF", "*.pdf"), ("Todos", "*.*")],
                title="Guardar informe PDF"
            )
            if ruta:
                with open(ruta, "wb") as f:
                    f.write(pdf_bytes)
                messagebox.showinfo("Éxito", f"PDF guardado en:\n{ruta}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo generar PDF:\n{e}")

    # -----------------------------------------------------------------
    #  Acerca de
    # -----------------------------------------------------------------
    def _mostrar_acerca_de(self):
        messagebox.showinfo(
            "Acerca de",
            "Software de Control de Laboratorio Escolar\nVersión 4.0\n"
            "Hecho con Python y Tkinter\nAlmacenamiento en JSON"
        )

    # -----------------------------------------------------------------
    #  Cierre
    # -----------------------------------------------------------------
    def on_closing(self):
        self.destroy()


if __name__ == "__main__":
    root = AppColegio()
    root.protocol("WM_DELETE_WINDOW", root.on_closing)
    root.mainloop()
