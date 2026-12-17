# -*- coding: utf-8 -*-
"""
Prueba del tiempo en una sesión LARGA (la ventana NO cambia).

Comprueba que:
  1. Se envían avisos de avance cada pocos segundos (parcial=True).
  2. Todos los avisos actualizan el MISMO registro (no duplica).
  3. Al terminar, el registro queda cerrado (en_curso=False).
"""
import threading
import time

import agente
import database as db

# Aceleramos los tiempos para la prueba
agente.INTERVALO = 1        # revisa cada 1 s
agente.PRIMER_AVISO = 3     # primer aviso a los 3 s
agente.ACTUALIZAR = 3       # avisa el avance cada 3 s
agente.HEARTBEAT = 9999     # sin latido, no interesa aquí
agente.ventana_activa = lambda: "YouTube - Google Chrome"   # no cambia nunca

estado = {"conexion": "", "ventana": "", "ultimo": ""}
det = agente.detener_flag
det.clear()

h = threading.Thread(target=agente.hilo_captura, args=(estado, det), daemon=True)
h.start()

print("sesion abierta 10 segundos sin cambiar de ventana...")
time.sleep(10)
det.set()
h.join(timeout=6)

ip = agente.ip_local()
acts = db.obtener_actividad(ip)
con_sesion = [a for a in acts if a.get("sesion_id")]

print()
print("estado :", estado)
if not con_sesion:
    print("FALLO: no se registro nada")
else:
    # la sesion mas reciente y cuantos registros la conforman
    sid = con_sesion[0].get("sesion_id")
    mios = [a for a in con_sesion if a.get("sesion_id") == sid]
    a = mios[0]
    seg = db.obtener_segundos(a)
    print("sesion  :", sid)
    print("registros con esa sesion (esperado 1):", len(mios))
    print("ventana :", a.get("pagina") or a.get("aplicacion"))
    print("tiempo  :", db.formatear_tiempo(seg), f"({seg} s)")
    print("en_curso:", a.get("en_curso"), "(esperado False)")
    ok = (len(mios) == 1 and not a.get("en_curso") and 8 <= seg <= 14)
    print()
    print("RESULTADO:", "OK" if ok else "REVISAR")
