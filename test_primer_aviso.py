# -*- coding: utf-8 -*-
"""
Comprueba que con los tiempos REALES (PRIMER_AVISO=10, ACTUALIZAR=45)
el agente avisa a los 10 segundos qué tiene abierto el alumno.
Eso es lo que hace que el "Monitor en vivo" muestre datos casi al instante.
"""
import threading
import time

import agente
import database as db

print("PRIMER_AVISO =", agente.PRIMER_AVISO, "| ACTUALIZAR =", agente.ACTUALIZAR)

agente.INTERVALO = 1
agente.HEARTBEAT = 9999
agente.ventana_activa = lambda: "Fortnite"

estado = {"conexion": "", "ventana": "", "ultimo": ""}
det = agente.detener_flag
det.clear()

t0 = time.time()
h = threading.Thread(target=agente.hilo_captura,
                     args=(estado, det), daemon=True)
h.start()

print("ventana fija 'Fortnite' durante 13 s (sin cambiar)...")
time.sleep(13)
ip = agente.ip_local()

# comprobar ANTES de detener: debe existir un registro en_curso
parciales = [a for a in db.obtener_actividad(ip)
             if a.get("en_curso") and a.get("aplicacion") == "Fortnite"]
print()
print("1) a los 13 s, registros EN CURSO de Fortnite (esperado 1):",
      len(parciales))
if parciales:
    a = parciales[0]
    print("   tiempo acumulado:", db.formatear_tiempo(db.obtener_segundos(a)))
    print("   en_curso:", a.get("en_curso"))

det.set()
h.join(timeout=6)

finales = [a for a in db.obtener_actividad(ip)
           if a.get("aplicacion") == "Fortnite" and not a.get("en_curso")]
print()
print("2) al detener, registros CERRADOS de Fortnite:", len(finales))
if finales:
    a = finales[0]
    print("   tiempo total:", db.formatear_tiempo(db.obtener_segundos(a)),
          "| en_curso:", a.get("en_curso"))

print()
print("3) monitor en vivo:")
for f in db.obtener_en_vivo():
    if f["ip"] == ip:
        print("   en_linea:", f["en_linea"], "| abriendo:", f["ventana"],
              "|", db.formatear_hace(f["desde"]))

ok = len(parciales) >= 1
print()
print("RESULTADO:", "OK" if ok else "REVISAR")

# limpiar
data = db._cargar()
if ip in data["actividades"]:
    data["actividades"][ip] = [a for a in data["actividades"][ip]
                               if a.get("aplicacion") != "Fortnite"]
    db._guardar(data)
print("registro de prueba borrado")
