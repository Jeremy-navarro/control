#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AGENTE DE CAPTURA AUTOMÁTICA  (va en la PC del ALUMNO)

- Corre en SEGUNDO PLANO: vive en la bandeja del sistema (icono junto al reloj).
- DOBLE CLIC en el icono de la bandeja -> pide CONTRASEÑA -> muestra la interfaz.
- En la interfaz se configura la IP del profesor (agregar / editar / borrar).
- Detecta qué ventana/programa está abierto y lo envía a la PC del profesor.
- Arranca solo cuando se enciende la PC (registrado en el inicio de Windows).
- Un "vigilante" lo relanza si alguien lo mata desde el Administrador de tareas.

La configuración se guarda OCULTA en AppData (carpeta oculta + cfg.dat en
base64), para que el alumno no pueda leer la IP del profesor.
"""

import base64
import ctypes
import hashlib
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uuid

# ============================================================
#  CONTRASEÑA PARA VER LA INTERFAZ / DETENER EL AGENTE
# ============================================================
CONTRASENA = "water oposum"
# ============================================================

INTERVALO = 10        # segundos entre revisiones
HEARTBEAT = 60        # segundos para avisar que la PC sigue encendida
ACTUALIZAR = 45       # segundos entre avisos de tiempo de la ventana actual
PRIMER_AVISO = 10     # primer aviso de "qué tiene abierto" (para el monitor)
CLAVE_INICIO = "ControlColegioAgente"   # nombre en el registro de Windows

user32 = ctypes.windll.user32
MI_TITULO = "Agente Control Colegio"    # ventana propia (no se registra)

# ------------------------------------------------------------
#  PALETA DE COLORES (oscura / moderna, igual que el Control)
# ------------------------------------------------------------
UI_FONDO   = "#0f172a"   # fondo de las ventanas
UI_TARJETA = "#1e293b"   # campos y recuadros
UI_BORDE   = "#334155"
UI_TEXTO   = "#e2e8f0"
UI_SUAVE   = "#94a3b8"
UI_VERDE   = "#6ee7b7"
UI_VERDE_BG = "#064e3b"
UI_ROJO    = "#f87171"
UI_ROJO_BG = "#451a1a"
UI_AZUL_BG = "#172554"
UI_AZUL_TX = "#60a5fa"
UI_GRIS_BG = "#334155"
UI_GRIS_TX = "#cbd5e1"
UI_AMBAR   = "#fbbf24"
UI_TITULO  = "#93c5fd"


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

# ------------------------------------------------------------
#  Carpetas y archivo de configuración
# ------------------------------------------------------------
if getattr(sys, "frozen", False):
    CARPETA = os.path.dirname(sys.executable)          # junto al .exe
    TEMPORAL = getattr(sys, "_MEIPASS", CARPETA)       # recursos del .exe
else:
    CARPETA = os.path.dirname(os.path.abspath(__file__))
    TEMPORAL = CARPETA

# ------------------------------------------------------------
#  CONFIGURACIÓN GUARDADA EN OCULTO
#  Los alumnos no deben encontrar ni leer la IP del profesor:
#   - Carpeta oculta en AppData (atributo OCULTO + SISTEMA)
#   - Archivo "cfg.dat" (sin extensión .json)
#   - Contenido en base64 (si lo abren, no se entiende)
# ------------------------------------------------------------
def _carpeta_oculta():
    base = (os.environ.get("LOCALAPPDATA")
            or os.path.join(os.environ.get("USERPROFILE", "."), "AppData", "Local"))
    return os.path.join(base, "Microsoft", "Windows", "ShellCache")


CONFIG_OCULTO = os.path.join(_carpeta_oculta(), "cfg.dat")
CONFIG_VISIBLE = os.path.join(CARPETA, "config_agente.json")   # solo para migrar

# atributos de Windows: OCULTO=0x02, SISTEMA=0x04
ATRIB_OCULTO_SISTEMA = 0x02 | 0x04

_config_lock = threading.Lock()


def _ocultar_en_windows(ruta):
    """Marca archivo/carpeta como OCULTO + SISTEMA en Windows."""
    try:
        ctypes.windll.kernel32.SetFileAttributesW(ruta, ATRIB_OCULTO_SISTEMA)
    except Exception:
        pass


def _asegurar_carpeta_oculta():
    """Crea la carpeta oculta si no existe y la marca como oculta."""
    carpeta = _carpeta_oculta()
    try:
        if not os.path.isdir(carpeta):
            os.makedirs(carpeta, exist_ok=True)
        _ocultar_en_windows(carpeta)
    except Exception:
        pass


def _escribir_oculto(ruta, contenido):
    """
    Escribe bytes en un archivo y lo deja OCULTO + SISTEMA.

    OJO: Windows NO permite escribir sobre un archivo que ya tiene el
    atributo SISTEMA (PermissionError), así que hay que ponerlo en
    NORMAL, escribir, y volver a ocultarlo. Sin esto, la SEGUNDA vez
    que el alumno guarda la IP fallaría en silencio.
    """
    _asegurar_carpeta_oculta()
    try:
        ctypes.windll.kernel32.SetFileAttributesW(ruta, 0x80)   # NORMAL
    except Exception:
        pass
    with open(ruta, "wb") as f:
        f.write(contenido)
    _ocultar_en_windows(ruta)


def _leer_config():
    """Lee la config oculta. Si no existe, migra la vieja (junto al .exe)."""
    # 1) Intentar la oculta (base64)
    try:
        with open(CONFIG_OCULTO, "rb") as f:
            texto = base64.b64decode(f.read()).decode("utf-8")
        return json.loads(texto)
    except Exception:
        pass

    # 2) Migrar el config_agente.json viejo y BORRARLO de la vista
    try:
        with open(CONFIG_VISIBLE, "r", encoding="utf-8") as f:
            datos = json.load(f)
        _escribir_config(datos)
        try:
            os.remove(CONFIG_VISIBLE)
        except Exception:
            pass
        return datos
    except Exception:
        pass
    return None


def _escribir_config(datos):
    """Escribe la config oculta en base64 y la marca como oculta."""
    crudo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    _escribir_oculto(CONFIG_OCULTO, base64.b64encode(crudo))


# ------------------------------------------------------------
#  COLA OFFLINE
#  Si el profesor no está disponible (app cerrada, red caída, otra
#  subred...), los registros NO se pierden: se guardan aquí y se
#  reenvían solos en cuanto el profesor vuelva a responder.
# ------------------------------------------------------------
COLA_OCULTA = os.path.join(_carpeta_oculta(), "syscache.dat")
COLA_TOPE = 5000          # tope de registros en cola (no llenar el disco)
_cola_lock = threading.Lock()


def _leer_cola():
    """Devuelve la lista de registros pendientes ([] si no hay nada)."""
    with _cola_lock:
        try:
            with open(COLA_OCULTA, "rb") as f:
                datos = json.loads(base64.b64decode(f.read()).decode("utf-8"))
            return datos if isinstance(datos, list) else []
        except Exception:
            return []


def _guardar_cola(items):
    """Guarda la cola completa (oculta + base64, igual que la config)."""
    with _cola_lock:
        crudo = json.dumps(items, ensure_ascii=False).encode("utf-8")
        _escribir_oculto(COLA_OCULTA, base64.b64encode(crudo))


def encolar(titulo, segundos, sesion, parcial):
    """Añade un registro a la cola de pendientes. Devuelve cuántos hay."""
    items = _leer_cola()
    items.append({
        "t": titulo,
        "s": int(round(float(segundos))),
        "i": sesion,
        "p": bool(parcial),
        "ts": int(time.time()),
    })
    if len(items) > COLA_TOPE:
        items = items[-COLA_TOPE:]        # descartamos lo más viejo
    _guardar_cola(items)
    return len(items)


def pendientes():
    """Cuántos registros esperan enviarse."""
    return len(_leer_cola())


def vaciar_cola():
    """
    Intenta enviar todo lo guardado. Devuelve cuántos quedan pendientes.
    Si falla uno, para (si no responde ahora, no responderá al siguiente).
    """
    items = _leer_cola()
    if not items:
        return 0
    ip_pc = ip_local()
    fallidos = []
    for i, it in enumerate(items):
        try:
            enviar(it.get("t", ""), it.get("s", 0), ip_pc,
                   sesion_id=it.get("i", ""), parcial=bool(it.get("p")))
        except Exception:
            fallidos = items[i:]          # del que falló en adelante
            break
    _guardar_cola(fallidos)
    return len(fallidos)


def ruta_icono():
    """Busca icono_colegio.ico (junto al .exe o dentro de los recursos)."""
    for carpeta in (CARPETA, TEMPORAL):
        ruta = os.path.join(carpeta, "icono_colegio.ico")
        if os.path.exists(ruta):
            return ruta
    return None


def cargar_config():
    """Lee la configuración (guardada en oculto). Si no existe, valores vacíos."""
    por_defecto = {"ip_profesor": "", "puerto": 5050, "arranque": True}
    datos = _leer_config()
    if datos:
        por_defecto.update(datos)
    return por_defecto


def guardar_config(ip_profesor, puerto, arranque=None):
    """Guarda la IP del profesor (y el flag de arranque) en la config oculta."""
    with _config_lock:
        datos = _leer_config() or {}
        datos["ip_profesor"] = ip_profesor
        datos["puerto"] = int(puerto)
        if arranque is not None:
            datos["arranque"] = bool(arranque)
        datos.setdefault("arranque", True)
        _escribir_config(datos)


def servidor_url():
    """URL base del servidor del profesor ('' si no está configurado)."""
    cfg = cargar_config()
    ip = (cfg.get("ip_profesor") or "").strip()
    if not ip:
        return ""
    return f"http://{ip}:{cfg.get('puerto', 5050)}"


# ------------------------------------------------------------
#  Detección de ventana activa
# ------------------------------------------------------------
def ventana_activa():
    """Devuelve el título de la ventana en primer plano ('' si es la nuestra)."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    largo = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(largo + 1)
    user32.GetWindowTextW(hwnd, buf, largo + 1)
    titulo = buf.value
    if titulo.startswith(MI_TITULO):
        return ""   # es nuestra propia ventana -> ignorar
    return titulo


def ip_local():
    """Descubre la IP propia de esta PC."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def enviar(titulo, segundos, ip_pc, tipo="ventana",
           sesion_id="", parcial=False):
    """
    Envía un registro al servidor del profesor.
    - segundos: duración en SEGUNDOS (entero, preciso)
    - tipo='ventana' -> registrar actividad; tipo='heart' -> solo latido.
    - sesion_id: id de la sesión (el profesor actualiza en vez de duplicar)
    - parcial=True: la sesión sigue abierta (es un avance, no el final)
    Lanza excepción si no hay servidor configurado o no responde.
    """
    url = servidor_url()
    if not url:
        raise RuntimeError("Sin configurar")
    cuerpo = json.dumps({
        "ip": ip_pc,
        "ip_retorno": ip_hacia_profesor(),
        "titulo": titulo,
        "duracion_seg": int(round(float(segundos))),
        "tipo": tipo,
        "sesion_id": sesion_id,
        "parcial": parcial,
    }).encode("utf-8")
    req = urllib.request.Request(
        url + "/actividad",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5)


def probar_conexion():
    """Prueba si el servidor del profesor responde. Devuelve (ok, mensaje)."""
    url = servidor_url()
    if not url:
        return False, "Primero guarda la IP del profesor."
    try:
        enviar("", 0, ip_local(), tipo="heart")
        return True, "Conectado con el profesor."
    except Exception as e:
        return False, f"Sin conexion: {e.__class__.__name__}"


def ip_hacia_profesor():
    """IP propia desde la que esta PC habla con el profesor.

    Si el profesor está en una VPN (100.x), esta PC también sale por ahí,
    así que el profesor puede DEVOLVERLE órdenes por esa misma IP
    (ver pantalla, bloquear, apagar...).
    """
    cfg = cargar_config()
    ip = (cfg.get("ip_profesor") or "").strip()
    if not ip:
        return ip_local()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((ip, int(cfg.get("puerto", 5050))))   # no manda paquetes
        return s.getsockname()[0]
    except Exception:
        return ip_local()
    finally:
        s.close()


# ------------------------------------------------------------
#  SERVIDOR DE ÓRDENES DEL PROFESOR (puerto 5051)
#  - Ver pantalla, bloquear, apagar y reiniciar la PC del alumno.
#  - TODA orden exige la contraseña del agente (water oposum).
#  - El profesor lo usa desde el "Monitor en vivo".
# ------------------------------------------------------------
PUERTO_COMANDOS = 5051


def _capturar_pantalla_b64():
    """Captura la pantalla y la devuelve en base64 (JPEG comprimido)."""
    import io
    from PIL import ImageGrab
    img = ImageGrab.grab()
    ancho, alto = img.size
    if ancho > 960:                       # reducir para que viaje rápido
        img = img.resize((960, int(alto * 960 / ancho)))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=55)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def servidor_comandos():
    """Escucha al profesor en el puerto 5051 (hilo de fondo, daemon).

    POST /comando  {"comando": "...", "clave": "..."}
      - prueba    -> comprueba que el agente responde
      - pantalla  -> devuelve la captura de pantalla (base64)
      - bloquear  -> bloquea la PC (Windows + L)
      - apagar    -> apaga en 15 segundos
      - reiniciar -> reinicia en 15 segundos
    """
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Manejador(BaseHTTPRequestHandler):

        def do_POST(self):
            try:
                largo = int(self.headers.get("Content-Length", 0))
                datos = json.loads(self.rfile.read(largo) or b"{}")

                # --- Contraseña SIEMPRE obligatoria ---
                if not clave_correcta(str(datos.get("clave") or "")):
                    self._responder(403, {"ok": False,
                                          "error": "Contraseña incorrecta"})
                    return

                cmd = str(datos.get("comando") or "")

                if cmd == "prueba":
                    self._responder(200, {"ok": True,
                                          "mensaje": "Agente listo"})

                elif cmd == "pantalla":
                    try:
                        b64 = _capturar_pantalla_b64()
                        self._responder(200, {"ok": True, "imagen": b64})
                    except Exception as e:
                        self._responder(500, {"ok": False,
                                              "error": f"Pantalla: {e}"})

                elif cmd == "bloquear":
                    # NO PROBAR en la PC del profesor: bloquea el equipo
                    ctypes.windll.user32.LockWorkStation()
                    self._responder(200, {"ok": True, "mensaje": "Bloqueando"})

                elif cmd == "apagar":
                    # NO PROBAR en la PC del profesor: apaga el equipo
                    subprocess.Popen(["shutdown", "/s", "/t", "15"])
                    self._responder(200, {"ok": True,
                                          "mensaje": "Apagando en 15 s"})

                elif cmd == "reiniciar":
                    # NO PROBAR en la PC del profesor: reinicia el equipo
                    subprocess.Popen(["shutdown", "/r", "/t", "15"])
                    self._responder(200, {"ok": True,
                                          "mensaje": "Reiniciando en 15 s"})

                else:
                    self._responder(400, {"ok": False,
                                          "error": "Comando desconocido"})

            except Exception as e:
                try:
                    self._responder(500, {"ok": False, "error": str(e)})
                except Exception:
                    pass

        def _responder(self, codigo, obj):
            cuerpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *args):
            pass   # silencio

    try:
        srv = HTTPServer(("0.0.0.0", PUERTO_COMANDOS), Manejador)
    except OSError:
        return   # puerto ocupado (ya hay otro agente escuchando)
    srv.serve_forever()


# ------------------------------------------------------------
#  Contraseña
# ------------------------------------------------------------
def clave_correcta(texto):
    """Compara hashes SHA-256 para no dejar la contraseña en claro."""
    if texto is None:
        return False
    h = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    esperado = hashlib.sha256(CONTRASENA.encode("utf-8")).hexdigest()
    return h == esperado


def proceso_vivo(pid):
    """Comprueba si un proceso existe (sin matarlo)."""
    try:
        kernel32 = ctypes.windll.kernel32
        h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            kernel32.CloseHandle(h)
            return True
        return False
    except Exception:
        return False


# ------------------------------------------------------------
#  Arranque automático con Windows (HKCU - no requiere administrador)
# ------------------------------------------------------------
RUTA_INICIO = r"Software\Microsoft\Windows\CurrentVersion\Run"


def registrar_inicio():
    """Se registra en el inicio de Windows para arrancar al prender la PC."""
    # Si el usuario lo desactivó desde la interfaz, no lo volvemos a poner
    if not cargar_config().get("arranque", True):
        return
    try:
        import winreg
        if getattr(sys, "frozen", False):
            comando = f'"{sys.executable}" --minimizado'
        else:
            comando = f'"{sys.executable}" "{os.path.abspath(__file__)}" --minimizado'
        clave = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUTA_INICIO, 0, winreg.KEY_SET_VALUE,
        )
        winreg.SetValueEx(clave, CLAVE_INICIO, 0, winreg.REG_SZ, comando)
        winreg.CloseKey(clave)
    except Exception:
        pass


def inicio_activado():
    """True si el agente esta registrado para arrancar con Windows."""
    try:
        import winreg
        clave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUTA_INICIO, 0,
                               winreg.KEY_READ)
        winreg.QueryValueEx(clave, CLAVE_INICIO)
        winreg.CloseKey(clave)
        return True
    except Exception:
        return False


def eliminar_inicio():
    """Quita el arranque automatico con Windows (no borra nada mas)."""
    try:
        import winreg
        clave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUTA_INICIO, 0,
                               winreg.KEY_SET_VALUE)
        winreg.DeleteValue(clave, CLAVE_INICIO)
        winreg.CloseKey(clave)
        return True
    except FileNotFoundError:
        return True   # ya estaba quitado
    except Exception:
        return False


# ------------------------------------------------------------
#  Hilo de captura (lo que hace el trabajo de fondo)
# ------------------------------------------------------------
def hilo_captura(estado, detener, en_prueba=False):
    """
    Mira la ventana activa cada X segundos y la envía al profesor.

    El tiempo se calcula así:
      - Al CAMBIAR de ventana se envía el total de la anterior.
      - Cada ACTUALIZAR segundos se envía un AVANCE de la ventana actual
        (para que una sesión larga no se pierda si nunca cambias o si
        apagan la PC).
      - Al detener el agente se envía el último tramo pendiente.
    """
    ip_pc = ip_local()
    actual = ""
    sesion = ""
    inicio = time.time()
    ultimo_heart = time.time()
    proximo_aviso = 0.0
    ultimo_retry_cola = 0.0
    enviadas = 0
    paso_prueba = 0
    intervalo = 2 if en_prueba else INTERVALO
    simulados = ["YouTube - Google Chrome",
                 "Minecraft 1.20",
                 "Archivo sin titulo - Bloc de notas"]

    def transmitir(ventana, id_sesion, desde, parcial):
        """Envía la ventana con su duración en segundos.

        Devuelve los segundos, o None si no se envió (tramo tan corto
        que no vale la pena registrarlo, p. ej. un alt-tab de 0 s).
        Si el profesor no responde, el registro queda GUARDADO en la
        cola offline para reenviarlo después (no se pierde nada).
        """
        segundos = time.time() - desde
        if not parcial and segundos < 1:
            return None          # ruido: menos de 1 segundo
        try:
            enviar(ventana, segundos, ip_pc,
                   sesion_id=id_sesion, parcial=parcial)
            estado["ultimo"] = f"Enviado: {ventana[:40]}"
            estado["conexion"] = "Conectado"
        except Exception as e:
            n = encolar(ventana, segundos, id_sesion, parcial)
            estado["conexion"] = f"Sin conexion ({e.__class__.__name__})"
            estado["ultimo"] = f"Guardado en cola ({n} pendiente(s))"
        return segundos

    while not detener.is_set():
        if en_prueba:
            titulo = simulados[paso_prueba % len(simulados)]
        else:
            titulo = ventana_activa()

        # ---------- Cambió de ventana: cerramos la anterior ----------
        if titulo != actual:
            if actual:
                seg = transmitir(actual, sesion, inicio, parcial=False)
                if seg is not None:
                    enviadas += 1
                    if en_prueba:
                        print(f"[{time.strftime('%H:%M:%S')}] {actual} "
                              f"({int(seg)} s)", flush=True)
            if titulo:
                actual = titulo
                sesion = uuid.uuid4().hex[:12]   # id único de esta sesión
                inicio = time.time()
                # primer aviso pronto (PRIMER_AVISO) para que el monitor
                # del profesor vea al instante qué tiene abierto
                proximo_aviso = time.time() + PRIMER_AVISO
                estado["ventana"] = actual
            else:
                # Sin ventana (PC bloqueada / escritorio vacío):
                # no acumulamos tiempo de más.
                actual, sesion = "", ""
                estado["ventana"] = "(sin ventana)"
            if en_prueba:
                paso_prueba += 1

        # ---------- Misma ventana: avisar el avance del tiempo ----------
        elif actual and time.time() >= proximo_aviso:
            transmitir(actual, sesion, inicio, parcial=True)
            proximo_aviso = time.time() + ACTUALIZAR

        # ---------- Latido: avisar que la PC sigue encendida ----------
        if time.time() - ultimo_heart >= HEARTBEAT:
            try:
                enviar(actual, 0, ip_pc, tipo="heart")
                estado["conexion"] = "Conectado"
            except Exception as e:
                estado["conexion"] = f"Sin conexion ({e.__class__.__name__})"
            ultimo_heart = time.time()

        # ---------- Cola offline: reintentar cada 30 s ----------
        # Si el profesor estaba cerrado o en otra red, ahora puede estar
        # disponible: mandamos todo lo guardado.
        if time.time() - ultimo_retry_cola >= 30:
            ultimo_retry_cola = time.time()
            if pendientes():
                if vaciar_cola() == 0:
                    estado["ultimo"] = "Cola enviada al profesor"

        if en_prueba and enviadas >= 3:
            print("Modo test finalizado.", flush=True)
            break

        detener.wait(intervalo)

    # ---------- Al detener: enviar lo que quedaba pendiente ----------
    if actual and sesion:
        transmitir(actual, sesion, inicio, parcial=False)


# ------------------------------------------------------------
#  BANDEJA DEL SISTEMA (tray) - clic para abrir
# ------------------------------------------------------------
def crear_bandeja(cola, detener):
    """
    Icono en la bandeja junto al reloj.
    - Clic IZQUIERDO -> pide contraseña -> abre la interfaz.
    - Clic DERECHO   -> menú con «Abrir» / «Ocultar» / «Detener agente».
    Devuelve el icono (para poder detenerlo al salir).

    NO se muestran notificaciones: Windows tapa el icono con la burbuja
    y el clic se pierde.
    """
    import pystray
    from PIL import Image

    ruta = ruta_icono()
    if not ruta:
        return None
    imagen = Image.open(ruta)

    def al_abrir(*_args):
        """Clic izquierdo del icono o «Abrir» del menú -> contraseña."""
        cola.put("abrir")

    menu = pystray.Menu(
        pystray.MenuItem("Abrir", al_abrir, default=True),
        pystray.MenuItem("Ocultar", lambda: cola.put("ocultar")),
        pystray.MenuItem("Detener agente", lambda: cola.put("detener")),
    )

    icono = pystray.Icon("AgenteColegio", imagen,
                         "Agente Control Colegio - Clic izquierdo para abrir",
                         menu)
    return icono


# ------------------------------------------------------------
#  Interfaz del agente (solo se ve tras poner la contraseña)
# ------------------------------------------------------------
def crear_interfaz(cola, estado, detener_flag):
    """Ventana de configuración del agente. Devuelve la raíz de Tk."""
    import tkinter as tk
    from tkinter import messagebox

    raiz = tk.Tk()
    raiz.title(MI_TITULO)
    raiz.geometry("440x400")
    raiz.resizable(False, False)
    raiz.configure(bg=UI_FONDO)
    titulo_oscuro(raiz)
    raiz.withdraw()   # arranca OCULTA: solo se ve tras la contraseña

    # --- Titulo ---
    tk.Label(raiz, text="AGENTE DE SUPERVISION", font=("Segoe UI", 13, "bold"),
             bg=UI_FONDO, fg=UI_TITULO).pack(pady=(12, 2))
    tk.Label(raiz, text=f"Esta PC: {ip_local()}", font=("Segoe UI", 9),
             bg=UI_FONDO, fg=UI_SUAVE).pack()
    lbl_estado = tk.Label(raiz, text=estado["conexion"], font=("Segoe UI", 9, "bold"),
                          fg=UI_VERDE if estado.get("conexion") == "Conectado"
                          else UI_ROJO, bg=UI_FONDO)
    lbl_estado.pack(pady=(2, 8))

    # Registros guardados esperando poder enviarse (cola offline)
    lbl_cola = tk.Label(raiz, text="", font=("Segoe UI", 8),
                        bg=UI_FONDO, fg=UI_AMBAR)
    lbl_cola.pack()

    # --- Configuracion: IP del profesor en cuadritos ---
    marco = tk.LabelFrame(raiz, text=" IP del profesor ", font=("Segoe UI", 9, "bold"),
                          bg=UI_FONDO, fg=UI_TITULO, padx=8, pady=8,
                          highlightbackground=UI_BORDE)
    marco.pack(fill="x", padx=14, pady=4)

    fila = tk.Frame(marco, bg=UI_FONDO)
    fila.pack()

    tk.Label(fila, text="IP:", bg=UI_FONDO, fg=UI_TEXTO).pack(side="left")
    cuadros = []
    for i in range(4):
        if i > 0:
            tk.Label(fila, text=".", bg=UI_FONDO, fg=UI_TEXTO,
                     font=("Segoe UI", 10, "bold")).pack(side="left")
        c = tk.Entry(fila, width=4, justify="center", font=("Segoe UI", 10),
                     bg=UI_TARJETA, fg=UI_TEXTO, insertbackground=UI_TEXTO,
                     relief="solid", bd=1, highlightbackground=UI_BORDE)
        c.pack(side="left", padx=1)
        c.bind("<KeyRelease>", lambda e, idx=i: _autoavanzar(cuadros, idx))
        cuadros.append(c)

    tk.Label(fila, text="  Puerto:", bg=UI_FONDO, fg=UI_TEXTO).pack(side="left")
    entry_puerto = tk.Entry(fila, width=6, justify="center",
                            font=("Segoe UI", 10),
                            bg=UI_TARJETA, fg=UI_TEXTO,
                            insertbackground=UI_TEXTO,
                            relief="solid", bd=1, highlightbackground=UI_BORDE)
    entry_puerto.pack(side="left", padx=2)

    # Cargar lo que ya estuviera guardado
    cfg = cargar_config()
    partes = (cfg.get("ip_profesor") or "").split(".")
    if len(partes) == 4:
        for i in range(4):
            cuadros[i].insert(0, partes[i])
    entry_puerto.insert(0, str(cfg.get("puerto", 5050)))

    def leer_ip():
        vals = [c.get().strip() for c in cuadros]
        if not all(v.isdigit() and 0 <= int(v) <= 255 for v in vals):
            return None
        return ".".join(vals)

    def accion_guardar():
        ip = leer_ip()
        if not ip:
            messagebox.showerror("Error", "IP incompleta. Cada cuadrito debe tener un numero (0-255).")
            return
        puerto = entry_puerto.get().strip()
        if not puerto.isdigit() or not (1 <= int(puerto) <= 65535):
            messagebox.showerror("Error", "Puerto invalido.")
            return
        guardar_config(ip, puerto)
        ok, msg = probar_conexion()
        messagebox.showinfo("Guardado", f"IP guardada: {ip}:{puerto}\n{msg}")

    def accion_borrar():
        def hacer_borrar():
            for c in cuadros:
                c.delete(0, "end")
            guardar_config("", 5050)
            messagebox.showinfo("Borrado", "IP eliminada. El agente dejara de enviar.")

        pedir_clave(
            "Ingresa la contraseña para borrar la IP del profesor:",
            lambda: messagebox.askyesno(
                "Confirmar borrado", "Borrar la IP del profesor guardada?")
            and hacer_borrar()
        )

    botones = tk.Frame(marco, bg=UI_FONDO)
    botones.pack(pady=(8, 0))
    tk.Button(botones, text="Guardar IP", command=accion_guardar,
              bg=UI_VERDE_BG, fg=UI_VERDE, activebackground="#065f46",
              activeforeground=UI_VERDE, relief="flat", bd=0,
              font=("Segoe UI", 9, "bold"),
              width=12, cursor="hand2").pack(side="left", padx=4)
    tk.Button(botones, text="Probar", command=lambda: messagebox.showinfo(
        "Prueba", probar_conexion()[1]),
        bg=UI_AZUL_BG, fg=UI_AZUL_TX, activebackground="#1e40af",
        activeforeground=UI_AZUL_TX, relief="flat", bd=0,
        font=("Segoe UI", 9), width=8,
        cursor="hand2").pack(side="left", padx=4)
    tk.Button(botones, text="Borrar IP", command=accion_borrar,
        bg=UI_ROJO_BG, fg="#fca5a5", activebackground="#7f1d1d",
        activeforeground="#fca5a5", relief="flat", bd=0,
        font=("Segoe UI", 9), width=8,
        cursor="hand2").pack(side="left", padx=4)

    # --- Estado de la captura ---
    lbl_ventana = tk.Label(raiz, text="Ventana actual: -", font=("Segoe UI", 8),
                           fg=UI_SUAVE, bg=UI_FONDO)
    lbl_ventana.pack(pady=(6, 0))

    # --- Dialogo de contraseña (devuelve True si es correcta) ---
    # Guardia: solo UN cuadro de contraseña a la vez. Sin esto, dos clics
    # seguidos abrían dos cuadros y el segundo robaba el "grab" de Tk,
    # dejando la interfaz helada (imposible de usar).
    estado_clave = {"abierto": False}

    def pedir_clave(que_pide, al_aceptar):
        """Ventanita de contraseña. al_aceptar() se ejecuta si es correcta."""
        if estado_clave["abierto"]:
            return                       # ya hay un pedido de contraseña
        estado_clave["abierto"] = True
        # La ventana principal debe estar visible para que el Toplevel hijo
        # se mapee correctamente en Windows (aunque sea brevemente).
        raiz.deiconify()
        dlg = tk.Toplevel(raiz)
        dlg.title(f"{MI_TITULO} - Contraseña requerida")
        dlg.geometry("340x180")
        dlg.resizable(False, False)
        dlg.configure(bg=UI_FONDO)
        titulo_oscuro(dlg)
        dlg.transient(raiz)
        dlg.grab_set()
        dlg.attributes("-topmost", True)
        tk.Label(dlg, text=que_pide, font=("Segoe UI", 9),
                 bg=UI_FONDO, fg=UI_TEXTO, wraplength=300,
                 justify="center").pack(pady=(14, 6))
        entrada = tk.Entry(dlg, show="*", width=24, font=("Segoe UI", 10),
                           bg=UI_TARJETA, fg=UI_TEXTO,
                           insertbackground=UI_TEXTO, relief="solid", bd=1,
                           highlightbackground=UI_BORDE)
        entrada.pack(pady=4)
        entrada.focus_set()
        aviso = tk.Label(dlg, text="", fg=UI_ROJO, bg=UI_FONDO,
                         font=("Segoe UI", 8))
        aviso.pack()

        def cerrar():
            estado_clave["abierto"] = False
            try:
                dlg.destroy()
            except Exception:
                pass
            # Si se cancela, la ventana principal vuelve a ocultarse
            try:
                raiz.withdraw()
            except Exception:
                pass

        def verificar(event=None):
            if clave_correcta(entrada.get()):
                estado_clave["abierto"] = False
                dlg.destroy()
                al_aceptar()
            else:
                aviso.config(text="Contraseña incorrecta.")

        dlg.protocol("WM_DELETE_WINDOW", cerrar)
        entrada.bind("<Return>", verificar)
        tk.Button(dlg, text="Aceptar", command=verificar,
                  bg=UI_AZUL_BG, fg="white", activebackground="#1e40af",
                  activeforeground="white", relief="flat", bd=0,
                  font=("Segoe UI", 9, "bold"), width=12,
                  cursor="hand2").pack(pady=8)

    # --- Botones inferiores ---
    inferiores = tk.Frame(raiz, bg=UI_FONDO)
    inferiores.pack(side="bottom", fill="x", pady=10)

    def ocultar():
        """Se va a la bandeja (sigue capturando en segundo plano)."""
        raiz.withdraw()

    def detener():
        """Para detener obliga a poner la contraseña."""
        pedir_clave("Ingresa la contraseña para detener el agente:",
                    lambda: (detener_flag.set(), raiz.destroy()))

    # --- Boton de arranque con Windows ---
    def alternar_inicio():
        """Activa/DESACTIVA el arranque automatico con Windows."""
        def hacer_alterna(iniciar):
            if iniciar:
                _guardar_flag_inicio(True)
                registrar_inicio()
                actualizar_inicio()
                messagebox.showinfo("Activado", "Listo: arrancara solo con Windows.")
            else:
                if eliminar_inicio():
                    _guardar_flag_inicio(False)
                    actualizar_inicio()
                    messagebox.showinfo("Desactivado", "Listo: ya no arranca solo con Windows.")
        
        def confirmar_alterna():
            # Esta función se llama después de que la contraseña sea correcta
            # y muestra el cuadro de confirmación. Si el usuario confirma,
            # ejecuta la lógica real de alternar el arranque.
            if inicio_activado():
                # Caso: desactivar
                if messagebox.askyesno(
                        "Desactivar arranque",
                        "Quitar el arranque automatico con Windows?\n\n"
                        "El agente NO se iniciara solo al encender la PC "
                        "(tendras que abrirlo a mano cuando quieras usarlo)."):
                    if eliminar_inicio():
                        _guardar_flag_inicio(False)
                        actualizar_inicio()
                        messagebox.showinfo(
                            "Desactivado",
                            "Listo: ya no arranca solo con Windows.")
            else:
                # Caso: activar
                if messagebox.askyesno(
                        "Activar arranque",
                        "Activar el arranque automatico con Windows?\n\n"
                        "El agente se iniciara solo (oculto) cada vez que "
                        "se encienda la PC."):
                    _guardar_flag_inicio(True)
                    registrar_inicio()
                    actualizar_inicio()
                    messagebox.showinfo("Activado",
                                        "Listo: arrancara solo con Windows.")
        
        pedir_clave(
            "Ingresa la contraseña para alterar el arranque con Windows:",
            confirmar_alterna
        )

    def _guardar_flag_inicio(activo):
        """Guarda en la config oculta si el usuario quiere arranque automatico."""
        cfg = cargar_config()
        cfg["arranque"] = bool(activo)
        guardar_config(cfg.get("ip_profesor", ""), cfg.get("puerto", 5050),
                       arranque=bool(activo))

    def actualizar_inicio():
        """Cambia el texto del boton segun el estado actual."""
        activo = inicio_activado()
        if activo:
            btn_inicio.config(
                text="Desactivar arranque con Windows",
                bg=UI_ROJO_BG, fg="#fca5a5",
                activebackground="#7f1d1d", activeforeground="#fca5a5")
            lbl_inicio.config(
                text="Arranque con Windows: ACTIVO (se inicia solo al prender)",
                fg="#fca5a5")
        else:
            btn_inicio.config(
                text="Activar arranque con Windows",
                bg=UI_VERDE_BG, fg=UI_VERDE,
                activebackground="#065f46", activeforeground=UI_VERDE)
            lbl_inicio.config(
                text="Arranque con Windows: DESACTIVADO (abrir a mano)",
                fg=UI_VERDE)

    lbl_inicio = tk.Label(raiz, text="", font=("Segoe UI", 8),
                          bg=UI_FONDO, fg=UI_SUAVE)
    lbl_inicio.pack(side="bottom", pady=(0, 2))

    btn_inicio = tk.Button(inferiores, text="", command=alternar_inicio,
                           font=("Segoe UI", 9, "bold"), width=30,
                           relief="flat", bd=0, cursor="hand2")
    btn_inicio.pack(pady=2)
    actualizar_inicio()

    tk.Button(inferiores, text="Ocultar a la bandeja", command=ocultar,
              bg=UI_GRIS_BG, fg=UI_GRIS_TX, activebackground="#475569",
              activeforeground=UI_GRIS_TX, relief="flat", bd=0,
              font=("Segoe UI", 9), width=30,
              cursor="hand2").pack(pady=2)
    tk.Button(inferiores, text="Detener (pide contraseña)", command=detener,
              bg=UI_ROJO_BG, fg="#fca5a5", activebackground="#7f1d1d",
              activeforeground="#fca5a5", relief="flat", bd=0,
              font=("Segoe UI", 9, "bold"),
              width=30, cursor="hand2").pack(pady=2)

    # Cerrar con la X tambien se va a la bandeja (no detiene nada)
    raiz.protocol("WM_DELETE_WINDOW", ocultar)

    # --- Cola de acciones que llegan desde la bandeja ---
    def revisar_cola():
        try:
            while True:
                accion = cola.get_nowait()
                if accion == "abrir":
                    # Clic en la bandeja -> contraseña -> mostrar la interfaz
                    try:
                        estado_ventana = raiz.state()
                    except tk.TclError:
                        estado_ventana = "withdrawn"
                    if estado_ventana in ("normal", "zoomed", "iconic"):
                        # Ya está abierta: solo la traemos arriba
                        raiz.deiconify()
                        raiz.lift()
                        raiz.attributes("-topmost", True)
                        raiz.after(200,
                                   lambda: raiz.attributes("-topmost", False))
                    else:
                        pedir_clave(
                            "Clic en la bandeja.\n"
                            "Ingresa la contraseña para ver la interfaz:",
                            lambda: (raiz.deiconify(), raiz.lift(),
                                     raiz.attributes("-topmost", True),
                                     raiz.after(200, lambda: raiz.attributes(
                                         "-topmost", False))))
                elif accion == "ocultar":
                    raiz.withdraw()
                elif accion == "detener":
                    detener()
        except queue.Empty:
            pass
        raiz.after(200, revisar_cola)

    raiz.after(200, revisar_cola)

    # --- Actualizar el estado en pantalla cada segundo ---
    def refrescar():
        try:
            lbl_estado.config(text=estado["conexion"],
                              fg=UI_VERDE if estado["conexion"] == "Conectado" else UI_ROJO)
            v = estado.get("ventana") or "-"
            lbl_ventana.config(text=f"Ventana actual: {v[:48]}")
            n = pendientes()
            lbl_cola.config(
                text=(f"Sin conexion: {n} registro(s) guardado(s) "
                      f"para enviar despues" if n else ""))
            raiz.after(1000, refrescar)
        except Exception:
            pass

    raiz.after(1000, refrescar)
    return raiz


def _autoavanzar(cuadros, idx):
    """Salta al siguiente cuadrito al llegar a 3 digitos y limpia no-numericos."""
    caja = cuadros[idx]
    limpio = "".join(ch for ch in caja.get() if ch.isdigit())[:3]
    if limpio != caja.get():
        caja.delete(0, "end")
        caja.insert(0, limpio)
    if len(limpio) == 3 and idx < 3:
        cuadros[idx + 1].focus_set()


# ------------------------------------------------------------
#  Vigilante: relanza el agente si muere
# ------------------------------------------------------------
def comando_interno():
    if getattr(sys, "frozen", False):
        cmd = [sys.executable]
    else:
        cmd = [sys.executable, os.path.abspath(__file__)]
    cmd.append("--agente")
    if "--minimizado" in sys.argv:
        cmd.append("--minimizado")
    return cmd


def vigilante():
    """Proceso padre: mantiene vivo al agente."""
    registrar_inicio()
    while True:
        hijo = subprocess.Popen(comando_interno())
        codigo = hijo.wait()
        if codigo == 42:
            break                      # detención con contraseña correcta
        time.sleep(3)                  # relanzar tras caída


# ------------------------------------------------------------
#  LOCK JSON  (va en la MISMA CARPETA del agente, no en Temp)
#
#  En las PC de los alumnos el lock viejo estaba en %TEMP% y al
#  prender la PC daba «Access is denied» (permisos / antivirus),
#  impidiendo abrir el agente. Ahora es un JSON con el atributo
#  "activo" (true/false) + el PID, y SIEMPRE que haya un conflicto
#  o un "denied" se pide la CONTRASEÑA antes de continuar.
# ------------------------------------------------------------
LOCK_JSON = os.path.join(CARPETA, "agente_colegio.lock.json")
ATRIB_NORMAL = 0x80       # NORMAL: sin OCULTO/SISTEMA (esos causan «denied»)

# Locks VIEJOS: los que estaban en Temp y daban «Access is denied» al
# prender la PC del alumno. Se BUSCAN y se BORRAN en cada arranque para
# que el único que mande sea el JSON nuevo (LOCK_JSON).
LOCKS_VIEJOS = [
    os.path.join(os.environ.get("TEMP", "."), "agente_colegio.lock"),
    os.path.join(os.environ.get("TMP", "."), "agente_colegio.lock"),
    os.path.join(os.environ.get("TEMP", "."), "agente_colegio.lock.json"),
    os.path.join(os.environ.get("TMP", "."), "agente_colegio.lock.json"),
    os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Temp",
                 "agente_colegio.lock"),
    os.path.join(CARPETA, "agente_colegio.lock"),    # legacy junto al agente
]
LOCK_VIEJO_TEMP = LOCKS_VIEJOS[0]   # por si algún test lo referencia


def _normalizar_atributos(ruta):
    """Quita OCULTO/SISTEMA para poder volver a escribir el archivo."""
    try:
        ctypes.windll.kernel32.SetFileAttributesW(ruta, ATRIB_NORMAL)
    except Exception:
        pass


def _limpiar_locks_viejos():
    """Busca y BORRA los locks viejos (Temp y demás) en cada arranque.

    Así no vuelve a saltar nunca más el error «Access is denied» del
    archivo temporal: lo que manda es LOCK_JSON, el JSON nuevo que
    vive junto al agente.
    """
    vistos = {os.path.abspath(LOCK_JSON).lower()}
    for ruta in LOCKS_VIEJOS:
        try:
            r = os.path.abspath(ruta)
        except Exception:
            continue
        if r.lower() in vistos:
            continue
        vistos.add(r.lower())
        try:
            if not os.path.exists(r):
                continue
            _normalizar_atributos(r)    # por si tiene SISTEMA y daba denied
            os.remove(r)                # si aun así no se puede, no estorba
        except Exception:
            pass


def leer_lock(ruta):
    """Lee el lock JSON. Devuelve (datos, motivo).

    motivo: None (ok o archivo inexistente) | "denegado" | "corrupto"
    """
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return (datos if isinstance(datos, dict) else None), None
    except FileNotFoundError:
        return None, None
    except PermissionError:
        return None, "denegado"      # Windows no deja leerlo
    except Exception:
        return None, "corrupto"      # JSON roto o vacío


def escribir_lock(ruta, datos):
    """Escribe el lock JSON. Devuelve None si fue bien, o el motivo del fallo."""
    _normalizar_atributos(ruta)      # Windows exige NORMAL antes de escribir
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
        return None
    except PermissionError:
        return "denegado"
    except Exception:
        return "error"


def _datos_lock(activo, autorizado=False):
    """Contenido del lock JSON.

    `autorizado` registra que ya se escribi? la contrase?a correcta en este
    arranque, para no volver a pedirla al iniciar la PC mientras el agente
    siga vivo.
    """
    return {
        "activo": bool(activo),
        "pid": os.getpid(),
        "inicio": int(time.time()),
        "equipo": socket.gethostname(),
        "autorizado": bool(autorizado),
    }


def liberar_lock(ruta):
    """Al salir: pone "activo": false en el JSON (no borra el archivo)."""
    datos, _ = leer_lock(ruta)
    try:
        pid = int((datos or {}).get("pid") or 0)
    except Exception:
        pid = 0
    if pid and pid != os.getpid():
        return                      # el lock ya es de OTRO agente: no tocarlo
    escribir_lock(ruta, _datos_lock(False, autorizado=False))


def _pid_parece_nuestro(pid):
    """True si ese PID sigue vivo y sigue siendo el agente.

    Evita el problema de Windows de reutilizar PIDs: si el PID viejo
    ahora es de otro programa, NO es un duplicado y se puede arrancar.
    """
    if not proceso_vivo(pid):
        return False
    propio = os.path.basename(sys.executable).lower()
    try:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                           capture_output=True, text=True, timeout=5)
        partes = (r.stdout or "").strip().split()
        if len(partes) < 2 or not partes[1].isdigit() or int(partes[1]) != pid:
            return False             # el proceso ya no existe
        return partes[0].lower() == propio
    except Exception:
        return True                  # sin tasklist: nos fiamos de que esté vivo


def pedir_clave_arranque(mensaje):
    """Cuadro de contraseña que se usa AL ARRANCAR (lock ocupado o denied).

    Devuelve True solo si se escribe la contraseña correcta.
    Si no se puede abrir la ventana, devuelve False (no se arriesga).
    """
    import tkinter as tk
    try:
        raiz = tk.Tk()
    except Exception:
        return False
    resultado = {"ok": False}
    try:
        raiz.title(f"{MI_TITULO} - Contraseña requerida")
        raiz.geometry("430x210")
        raiz.resizable(False, False)
        raiz.configure(bg=UI_FONDO)
        raiz.attributes("-topmost", True)
        titulo_oscuro(raiz)
        tk.Label(raiz, text=mensaje, font=("Segoe UI", 9), bg=UI_FONDO,
                 fg=UI_TEXTO, wraplength=400, justify="left"
                 ).pack(pady=(14, 6), padx=10)
        entrada = tk.Entry(raiz, show="*", width=26, font=("Segoe UI", 10),
                           bg=UI_TARJETA, fg=UI_TEXTO,
                           insertbackground=UI_TEXTO, relief="solid", bd=1,
                           highlightbackground=UI_BORDE)
        entrada.pack(pady=4)
        aviso = tk.Label(raiz, text="", fg=UI_ROJO, bg=UI_FONDO,
                         font=("Segoe UI", 8))
        aviso.pack()

        def cerrar():
            resultado["ok"] = False
            raiz.destroy()

        def verificar(_evento=None):
            if clave_correcta(entrada.get()):
                resultado["ok"] = True
                raiz.destroy()
            else:
                aviso.config(text="Contraseña incorrecta.")

        raiz.protocol("WM_DELETE_WINDOW", cerrar)
        raiz.bind("<Return>", verificar)
        tk.Button(raiz, text="Aceptar", command=verificar,
                  bg=UI_AZUL_BG, fg="white", activebackground="#1e40af",
                  activeforeground="white", relief="flat", bd=0,
                  font=("Segoe UI", 9, "bold"), width=12,
                  cursor="hand2").pack(pady=8)
        entrada.focus_set()
        raiz.after(150, raiz.lift)
        raiz.mainloop()
    finally:
        try:
            raiz.destroy()
        except Exception:
            pass
    return bool(resultado["ok"])


def adquirir_lock(ruta):
    """Prepara el lock JSON antes de arrancar. True = puede seguir el agente.

    - Libre u obsoleto (PID muerto o de otro programa) -> lo toma solo.
    - Ocupado por OTRO agente vivo, o «denied» al leer/escribir
      -> pide la CONTRASEÑA antes de tomar el control.
    """
    # Busca y mata TODO lock viejo (Temp y demás): solo manda el JSON nuevo
    _limpiar_locks_viejos()

    datos, motivo = leer_lock(ruta)
    conflictivo = False
    detalle = ""

    if motivo == "denegado":
        conflictivo = True
        detalle = (f"No se pudo leer el archivo de bloqueo (acceso denegado):\n{ruta}")
    elif motivo == "corrupto" or datos is None:
        conflictivo = False         # no existe o está roto: se rehace solo
    elif datos.get("activo"):
        try:
            pid = int(datos.get("pid") or 0)
        except Exception:
            pid = 0
        if pid and pid != os.getpid() and _pid_parece_nuestro(pid):
            conflictivo = True
            detalle = f"Ya hay un agente corriendo en esta PC (PID {pid})."

    if conflictivo:
        # Si el lock ya esta autorizado (se dio la contrasena en este
        # arranque) y sigue siendo nuestro PID, no volvemos a pedirla.
        ya_autorizado = bool((datos or {}).get("autorizado"))
        try:
            pid_lock = int((datos or {}).get("pid") or 0)
        except Exception:
            pid_lock = 0
        if ya_autorizado and pid_lock == os.getpid():
            pass  # sesion ya autorizada: se toma el lock sin pedir clave
        elif not pedir_clave_arranque(
                f"{detalle}\n\n"
                "Ingresa la contraseña para tomar el control y continuar:"):
            return False            # sin contraseña -> este arranque se detiene

    fallo = escribir_lock(ruta, _datos_lock(True, autorizado=True))
    if fallo == "denegado" and not conflictivo:
        # Windows no deja escribir el lock (permisos / antivirus): se pide clave
        if not pedir_clave_arranque(
                "No se pudo escribir el archivo de bloqueo "
                "(acceso denegado):\n"
                f"{ruta}\n\nIngresa la contraseña para intentarlo de nuevo:"):
            return False
        fallo = escribir_lock(ruta, _datos_lock(True, autorizado=True))
    # Si aun así no se puede escribir, el agente sigue igualmente:
    # mejor correr sin lock que impedir que se abra el agente.
    return True


# ------------------------------------------------------------
#  Proceso agente: bandeja + interfaz + captura en hilo de fondo
# ------------------------------------------------------------
def agente():
    # Evitar doble instancia: lock JSON en la carpeta del agente
    lock = LOCK_JSON
    if not adquirir_lock(lock):
        os._exit(42)   # ya hay uno corriendo / sin contraseña -> se detiene

    estado = {"conexion": "Iniciando...", "ventana": "", "ultimo": ""}
    cola = queue.Queue()

    raiz = crear_interfaz(cola, estado, detener_flag)

    # Hilo de captura (segundo plano, no depende de la ventana)
    threading.Thread(target=hilo_captura, args=(estado, detener_flag),
                     daemon=True).start()

    # Servidor de órdenes del profesor (ver pantalla / bloquear / apagar)
    threading.Thread(target=servidor_comandos, daemon=True).start()

    # Icono en la bandeja del sistema
    icono = crear_bandeja(cola, detener_flag)
    if icono is not None:
        threading.Thread(target=icono.run, daemon=True).start()

    # Si vino del inicio de Windows, no muestra nada (ya arranca oculta)
    # La ventana queda oculta hasta que haya clic + contraseña.

    try:
        raiz.mainloop()
    finally:
        detener_flag.set()
        if icono is not None:
            try:
                icono.stop()
            except Exception:
                pass
        try:
            liberar_lock(lock)      # deja "activo": false en el JSON
        except Exception:
            pass
    os._exit(42)   # salida autorizada -> el vigilante no relanza


# ------------------------------------------------------------
#  Punto de entrada
# ------------------------------------------------------------
detener_flag = threading.Event()

if __name__ == "__main__":
    if "--agente" in sys.argv:
        agente()
    elif "--test" in sys.argv:
        estado = {"conexion": "", "ventana": "", "ultimo": ""}
        hilo_captura(estado, detener_flag, en_prueba=True)
    else:
        vigilante()
