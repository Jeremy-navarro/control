import json
import os
import sys
import threading
from datetime import datetime
from typing import List, Dict, Optional


def _carpeta_escribible(carpeta: str) -> bool:
    """Comprueba que se pueda guardar ahí (sin dejar basura)."""
    try:
        os.makedirs(carpeta, exist_ok=True)
        prueba = os.path.join(carpeta, ".prueba_escritura")
        with open(prueba, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(prueba)
        return True
    except Exception:
        return False


def _carpeta_datos() -> str:
    """Carpeta donde vive datos.json.

    OJO con el .exe (onefile): __file__ apunta a la carpeta TEMPORAL
    %TEMP%\\_MEIxxxx en la que PyInstaller extrae el programa, y esa
    carpeta se BORRA al cerrar la app. Por eso, al prender de nuevo la
    PC del profesor, se perdían las PCs registradas y había que volver
    a agregarlas. Con el .exe, los datos van JUNTO AL .EXE.

    Si ahí no se puede escribir (por ejemplo el .exe en Program Files),
    se usa una carpeta fija en AppData para no perder nada.
    """
    candidatas = []
    if getattr(sys, "frozen", False):
        candidatas.append(os.path.dirname(os.path.abspath(sys.executable)))
    else:
        candidatas.append(os.path.dirname(os.path.abspath(__file__)))
    base = (os.environ.get("LOCALAPPDATA")
            or os.path.join(os.environ.get("USERPROFILE", "."), "AppData", "Local"))
    candidatas.append(os.path.join(base, "ControlColegio"))
    for carpeta in candidatas:
        if _carpeta_escribible(carpeta):
            return carpeta
    return candidatas[-1]


DATA_PATH = os.path.join(_carpeta_datos(), "datos.json")
_LOCK = threading.Lock()  # evita conflictos entre el GUI y el servidor


def _migrar_datos_viejos():
    """
    Si el datos.json definitivo está vacío, recupera uno viejo.

    Busca, por si acaso, en la carpeta temporal de versiones anteriores
    del .exe (%TEMP%\\_MEIxxxx\\datos.json) por si la app se cerró mal y
    quedó algo guardado ahí.
    """
    try:
        if os.path.exists(DATA_PATH) and os.path.getsize(DATA_PATH) > 0:
            return
    except Exception:
        return
    temp = os.environ.get("TEMP", "")
    if not temp or not os.path.isdir(temp):
        return
    try:
        candidatas = []
        for nombre in os.listdir(temp):
            if nombre.startswith("_MEI"):
                ruta = os.path.join(temp, nombre, "datos.json")
                try:
                    if os.path.isfile(ruta) and os.path.getsize(ruta) > 0:
                        candidatas.append(ruta)
                except Exception:
                    pass
        # el más reciente primero
        candidatas.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        if not candidatas:
            return
        with open(candidatas[0], "r", encoding="utf-8") as f:
            datos = json.load(f)
        if isinstance(datos, dict) and datos.get("computadoras"):
            _guardar(datos)
    except Exception:
        pass


def _seguro(func):
    """Ejecuta la función con el bloqueo activo (evita escrituras cruzadas)."""
    def _interno(*args, **kwargs):
        with _LOCK:
            return func(*args, **kwargs)
    return _interno


def _cargar() -> Dict:
    """Lee todo el archivo JSON. Si no existe, devuelve estructura vacía."""
    if not os.path.exists(DATA_PATH):
        return {"computadoras": {}, "actividades": {}}
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _guardar(data: Dict) -> None:
    """Guarda la estructura completa en el JSON (escritura atómica)."""
    tmp = DATA_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_PATH)


# ------------------------------------------------------------------
#  TIEMPO: se guarda en SEGUNDOS (preciso) y se muestra legible
# ------------------------------------------------------------------
def formatear_tiempo(segundos) -> str:
    """
    Convierte segundos en texto entendible:
        45      -> "45 s"
        90      -> "1 min 30 s"
        1800    -> "30 min"
        4320    -> "1 h 12 min"
    """
    try:
        s = int(round(float(segundos)))
    except (TypeError, ValueError):
        return "-"
    if s <= 0:
        return "< 1 s"
    if s < 60:
        return f"{s} s"
    if s < 3600:
        m, sec = divmod(s, 60)
        return f"{m} min {sec:02d} s" if sec else f"{m} min"
    h, resto = divmod(s, 3600)
    m, _ = divmod(resto, 60)
    return f"{h} h {m:02d} min" if m else f"{h} h"


def obtener_segundos(act: Dict) -> int:
    """
    Devuelve la duración de una actividad en SEGUNDOS.
    Compatível con registros viejos que solo traen "duracion_minutos".
    """
    if act.get("duracion_segundos") is not None:
        try:
            return int(act["duracion_segundos"])
        except (TypeError, ValueError):
            pass
    try:
        return int(round(float(act.get("duracion_minutos", 0)) * 60))
    except (TypeError, ValueError):
        return 0


def formatear_hace(segundos) -> str:
    """Convierte segundos en 'hace 12 s', 'hace 3 min', 'hace 2 h'."""
    if segundos is None:
        return "-"
    try:
        s = max(0, int(segundos))
    except (TypeError, ValueError):
        return "-"
    if s < 60:
        return f"hace {s} s"
    if s < 3600:
        return f"hace {s // 60} min"
    return f"hace {s // 3600} h"


# ------------------------------------------------------------------
#  MONITOR EN VIVO
# ------------------------------------------------------------------
def obtener_en_vivo() -> List[Dict]:
    """
    Estado actual de TODAS las PCs, para el monitor en vivo.

    - en_linea: el agente mandó latido hace menos de 150 s
                (el latido viene cada 60 s, así que hay margen)
    - ventana : lo que está haciendo AHORA (sesión marcada en_curso)
    - desde   : cuánto tiempo lleva en esa ventana
    - hace    : cuándo se le vio por última vez
    """
    data = _cargar()
    ahora = datetime.now()
    filas = []

    for ip, comp in data.get("computadoras", {}).items():
        # --- latido / conexión ---
        en_linea, hace_visto = False, None
        visto = comp.get("ultimo_visto", "")
        if visto:
            try:
                dt = (ahora - datetime.strptime(
                    visto, "%Y-%m-%d %H:%M:%S")).total_seconds()
                if dt >= 0:
                    en_linea = dt <= 150
                    hace_visto = int(dt)
            except Exception:
                pass

        # --- qué está haciendo ahora (sesión abierta) ---
        ventana, app, desde_seg = "", "", None
        for a in data.get("actividades", {}).get(ip, []):
            if a.get("en_curso"):
                app = a.get("aplicacion", "")
                ventana = a.get("pagina", "") or app
                try:
                    desde_seg = int((ahora - datetime.strptime(
                        a["fecha"], "%Y-%m-%d %H:%M:%S")).total_seconds())
                    if desde_seg < 0:
                        desde_seg = 0
                except Exception:
                    desde_seg = None
                break

        filas.append({
            "ip": ip,
            "ip_retorno": comp.get("ip_retorno", ""),
            "nombre": comp.get("nombre", f"PC-{ip}"),
            "grupo": comp.get("grupo", "-"),
            "en_linea": en_linea,
            "hace": hace_visto,
            "ventana": ventana,
            "app": app,
            "desde": desde_seg,
        })

    # En línea primero, luego por grupo y nombre
    filas.sort(key=lambda f: (not f["en_linea"], f["grupo"], f["nombre"]))
    return filas


# ------------------------------------------------------------------
# Computadoras
# ------------------------------------------------------------------
def obtener_computadoras() -> List[Dict]:
    """Devuelve lista de computadoras [{ip, nombre, grupo, ultimo_visto}, ...]."""
    data = _cargar()
    resultado = []
    for ip, info in data["computadoras"].items():
        resultado.append({
            "ip": ip,
            "nombre": info.get("nombre", ""),
            "grupo": info.get("grupo", "Sin grupo"),
            "ultimo_visto": info.get("ultimo_visto", "nunca"),
            "ip_retorno": info.get("ip_retorno", ""),
        })
    # Ordenar por grupo y luego por nombre
    resultado.sort(key=lambda x: (x["grupo"].lower(), x["nombre"].lower()))
    return resultado


@_seguro
def agregar_computadora(ip: str, nombre: str, grupo: str = "Sin grupo") -> None:
    data = _cargar()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data["computadoras"][ip] = {
        "nombre": nombre,
        "grupo": grupo,
        "ultimo_visto": ahora,
    }
    # Asegurar lista de actividades vacía
    data["actividades"].setdefault(ip, [])
    _guardar(data)


@_seguro
def eliminar_computadora(ip: str) -> None:
    data = _cargar()
    data["computadoras"].pop(ip, None)
    data["actividades"].pop(ip, None)
    _guardar(data)


@_seguro
def editar_computadora(ip_vieja: str, ip_nueva: str, nombre: str, grupo: str = "Sin grupo") -> None:
    data = _cargar()
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if ip_vieja != ip_nueva:
        # Mover entrada
        info = data["computadoras"].pop(ip_vieja, {})
        data["computadoras"][ip_nueva] = {
            "nombre": nombre,
            "grupo": grupo,
            "ultimo_visto": ahora,
        }
        # Mover actividades
        if ip_vieja in data["actividades"]:
            data["actividades"][ip_nueva] = data["actividades"].pop(ip_vieja)
    else:
        data["computadoras"][ip_vieja]["nombre"] = nombre
        data["computadoras"][ip_vieja]["grupo"] = grupo
        data["computadoras"][ip_vieja]["ultimo_visto"] = ahora

    _guardar(data)


def obtener_nombre_por_ip(ip: str) -> str:
    data = _cargar()
    info = data["computadoras"].get(ip)
    return info["nombre"] if info else ip


def obtener_grupo_por_ip(ip: str) -> str:
    data = _cargar()
    info = data["computadoras"].get(ip)
    return info["grupo"] if info else "Sin grupo"


# ------------------------------------------------------------------
# Actividades (JSON)
# ------------------------------------------------------------------
@_seguro
def registrar_actividad(ip: str, aplicacion: str, pagina: str,
                        duracion_minutos: int, notas: str = "") -> None:
    """Guarda una actividad en el JSON de la IP indicada."""
    data = _cargar()
    data["actividades"].setdefault(ip, [])
    data["actividades"][ip].append({
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "aplicacion": aplicacion,
        "pagina": pagina,
        "duracion_minutos": duracion_minutos,
        "notas": notas,
    })
    # Actualizar último visto de la computadora si existe
    if ip in data["computadoras"]:
        data["computadoras"][ip]["ultimo_visto"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    _guardar(data)


def obtener_actividad(ip: str) -> List[Dict]:
    """Devuelve lista de actividades para una IP (ordenadas por fecha desc)."""
    data = _cargar()
    lista = data["actividades"].get(ip, [])
    # Copiar y ordenar
    resultado = sorted(lista, key=lambda x: x["fecha"], reverse=True)
    return resultado


def contar_registros_hoy() -> int:
    """Cuántos registros de actividad hay con fecha de HOY (para el dashboard)."""
    data = _cargar()
    hoy = datetime.now().strftime("%Y-%m-%d")
    total = 0
    for lista in data.get("actividades", {}).values():
        for act in lista:
            if str(act.get("fecha", "")).startswith(hoy):
                total += 1
    return total


# ------------------------------------------------------------------
# Captura automática (reportes de los agentes)
# ------------------------------------------------------------------
@_seguro
def actualizar_ultimo_visto(ip: str) -> None:
    """Latido del agente: solo marca que la PC está encendida."""
    data = _cargar()
    if ip in data["computadoras"]:
        data["computadoras"][ip]["ultimo_visto"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _guardar(data)


@_seguro
def guardar_ip_retorno(ip: str, ip_retorno: str) -> None:
    """Guarda la IP desde la que el alumno habla con el profesor.

    El profesor la usa para devolverle órdenes (ver pantalla, bloquear,
    apagar, reiniciar). Suele ser la misma IP, pero si el alumno está
    en otra red o por VPN puede ser distinta de la suya.
    """
    data = _cargar()
    if ip in data["computadoras"]:
        comp = data["computadoras"][ip]
        if comp.get("ip_retorno") != ip_retorno:
            comp["ip_retorno"] = ip_retorno
            _guardar(data)


@_seguro
def registrar_actividad_auto(ip: str, titulo: str, segundos: float,
                             sesion_id: str = "", parcial: bool = False) -> None:
    """
    Registra AUTOMÁTICAMENTE lo que el alumno abrió.

    - titulo:   "YouTube - Google Chrome" -> página "YouTube", app "Google Chrome"
    - segundos: cuánto tiempo estuvo en esa ventana (ENTERO, preciso)
    - sesion_id: identificador único de la sesión (mismo id = misma ventana)
    - parcial:  True = la sesión sigue abierta (avance periódico)
                False = la sesión terminó (cambió de ventana o se cerró)

    Si la misma sesion_id ya existía, se ACTUALIZA el tiempo en lugar de
    duplicar el registro (así una sesión larga no llena la lista de basura).

    Si la IP no estaba agregada, la crea sola en el grupo "Auto-detectadas".
    """
    data = _cargar()

    # Si nadie agregó esta PC, crearla automáticamente
    if ip not in data["computadoras"]:
        data["computadoras"][ip] = {
            "nombre": f"PC-{ip}",
            "grupo": "Auto-detectadas",
            "ultimo_visto": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    segundos = max(0, int(round(float(segundos))))

    # --- ¿Es una actualización de una sesión que ya conocemos? ---
    if sesion_id:
        for act in data["actividades"].get(ip, []):
            if act.get("sesion_id") == sesion_id:
                act["duracion_segundos"] = segundos
                act["duracion_minutos"] = round(segundos / 60, 2)
                act["en_curso"] = bool(parcial)
                if not parcial:
                    act["fecha_fin"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                data["computadoras"][ip]["ultimo_visto"] = \
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                _guardar(data)
                return

    # --- Sesión nueva: separar título en página y aplicación ---
    #   "YouTube - Google Chrome"        -> pagina="YouTube", app="Google Chrome"
    #   "Archivo sin título - Bloc de notas" -> pagina="Archivo sin título", app="Bloc de notas"
    partes = titulo.rsplit(" - ", 1)
    if len(partes) == 2:
        pagina, aplicacion = partes
    else:
        aplicacion, pagina = titulo, ""

    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data["actividades"].setdefault(ip, []).append({
        "fecha": ahora,
        "aplicacion": aplicacion,
        "pagina": pagina,
        "duracion_segundos": segundos,
        "duracion_minutos": round(segundos / 60, 2),   # compatibilidad vieja
        "sesion_id": sesion_id or "",
        "en_curso": bool(parcial),
        "notas": "automático",
    })
    data["computadoras"][ip]["ultimo_visto"] = ahora
    _guardar(data)


@_seguro
def eliminar_actividad(ip: str, fecha: str) -> None:
    """Elimina una actividad específica por IP y fecha."""
    data = _cargar()
    if ip in data["actividades"]:
        data["actividades"][ip] = [a for a in data["actividades"][ip] if a["fecha"] != fecha]
        _guardar(data)


# ------------------------------------------------------------------
# Informes en texto
# ------------------------------------------------------------------
def generar_texto_informe(ip: Optional[str] = None) -> str:
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lineas = []

    if ip:
        nombre = obtener_nombre_por_ip(ip)
        grupo = obtener_grupo_por_ip(ip)
        acts = obtener_actividad(ip)
        lineas.append("========================================")
        lineas.append("       INFORME DE ACTIVIDAD ESCOLAR     ")
        lineas.append("========================================")
        lineas.append(f"Computadora : {nombre} ({ip})")
        lineas.append(f"Grupo       : {grupo}")
        lineas.append(f"Fecha       : {ahora}")
        lineas.append(f"Registros   : {len(acts)}")
        lineas.append("----------------------------------------")
        total_seg = 0
        for a in acts:
            seg = obtener_segundos(a)
            total_seg += seg
            lineas.append(
                f"{a['fecha']} | App: {a.get('aplicacion','-')} | Web: {a.get('pagina','-')} | "
                f"Tiempo: {formatear_tiempo(seg)} | Notas: {a.get('notas','-')}"
            )
        lineas.append("----------------------------------------")
        lineas.append(f"Tiempo total registrado : {formatear_tiempo(total_seg)}")
        lineas.append("========================================")
    else:
        comps = obtener_computadoras()
        lineas.append("========================================")
        lineas.append("      INFORME GENERAL DE LABORATORIO    ")
        lineas.append("========================================")
        lineas.append(f"Fecha de reporte : {ahora}")
        lineas.append(f"Total PCs        : {len(comps)}")
        lineas.append("")
        for c in comps:
            acts = obtener_actividad(c["ip"])
            lineas.append(f"--- {c['nombre']} ({c['ip']}) - Grupo: {c['grupo']} ---")
            lineas.append(f"Registros : {len(acts)}")
            total_seg = 0
            for a in acts:
                seg = obtener_segundos(a)
                total_seg += seg
                lineas.append(
                    f"  {a['fecha']} | {a.get('aplicacion','-')} | "
                    f"{a.get('pagina','-')} | {formatear_tiempo(seg)}"
                )
            lineas.append(f"  Tiempo total: {formatear_tiempo(total_seg)}")
            lineas.append("")

    return "\n".join(lineas)


# ------------------------------------------------------------------
# Informe PDF (ReportLab)
# ------------------------------------------------------------------
def generar_pdf_desde_json(ip: Optional[str] = None) -> bytes:
    """Genera un PDF con el informe y devuelve los bytes."""
    from io import BytesIO
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter,
                            title="Informe de Actividad Escolar",
                            author="Software de Control Escolar")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleCustom", parent=styles["Title"],
                              fontSize=16, spaceAfter=12, alignment=1))
    styles.add(ParagraphStyle(name="SubCustom", parent=styles["Normal"],
                              fontSize=11, spaceAfter=8, alignment=1))

    elements = []
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if ip:
        nombre = obtener_nombre_por_ip(ip)
        grupo = obtener_grupo_por_ip(ip)
        acts = obtener_actividad(ip)

        elements.append(Paragraph("Informe de Actividad – Computadora", styles["TitleCustom"]))
        elements.append(Paragraph(f"{nombre} ({ip}) – Grupo: {grupo}", styles["SubCustom"]))
        elements.append(Spacer(1, 12))

        if not acts:
            elements.append(Paragraph("No se registraron actividades.", styles["Normal"]))
        else:
            total_seg = sum(obtener_segundos(a) for a in acts)
            data = [["Fecha", "Aplicación", "Página", "Duración", "Notas"]]
            for a in acts:
                data.append([
                    a.get("fecha", ""),
                    a.get("aplicacion", "-"),
                    a.get("pagina", "-"),
                    formatear_tiempo(obtener_segundos(a)),
                    a.get("notas", "-"),
                ])
            tabla = Table(data, colWidths=[110, 120, 140, 80, 150])
            tabla.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            elements.append(tabla)
            elements.append(Spacer(1, 8))
            elements.append(Paragraph(
                f"<b>Tiempo total: {formatear_tiempo(total_seg)}</b> "
                f"en {len(acts)} registros", styles["Normal"]))
    else:
        comps = obtener_computadoras()
        elements.append(Paragraph("Informe General – Todas las Computadoras", styles["TitleCustom"]))
        elements.append(Spacer(1, 12))
        elements.append(Paragraph(f"Fecha de reporte: {ahora}", styles["SubCustom"]))
        elements.append(Paragraph(f"Total de PCs: {len(comps)}", styles["SubCustom"]))
        elements.append(Spacer(1, 12))

        for c in comps:
            acts = obtener_actividad(c["ip"])
            elements.append(Paragraph(
                f"{c['nombre']} ({c['ip']}) – Grupo: {c['grupo']}", styles["SubCustom"]))
            if not acts:
                elements.append(Paragraph("  Sin registros de actividad.", styles["Normal"]))
            else:
                data = [["Fecha", "Aplicación", "Página", "Duración", "Notas"]]
                for a in acts:
                    data.append([
                        a.get("fecha", ""),
                        a.get("aplicacion", "-"),
                        a.get("pagina", "-"),
                        formatear_tiempo(obtener_segundos(a)),
                        a.get("notas", "-"),
                    ])
                tabla = Table(data, colWidths=[110, 100, 120, 90, 150])
                tabla.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]))
                elements.append(tabla)
            elements.append(Spacer(1, 10))

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()


# Recupera los datos de una versión vieja si el definitivo está vacío.
# TIENE QUE IR AL FINAL DEL ARCHIVO: usa _guardar().
_migrar_datos_viejos()