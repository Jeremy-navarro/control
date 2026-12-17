# -*- coding: utf-8 -*-
"""
Prueba de la COLA OFFLINE.

1. Se apunta el agente a un puerto muerto (simula profesor caido /
   otra red) -> los registros deben GUARDARSE, no perderse.
2. Se restaura la IP buena -> la cola debe VACIARSE sola.
"""
import threading
import time

import agente
import database as db

original = agente.cargar_config()
ip_ok = original["ip_profesor"]
puerto_ok = original["puerto"]

agente.INTERVALO = 1
agente.ACTUALIZAR = 9999      # sin avisos parciales en esta prueba
agente.HEARTBEAT = 9999       # sin latido
agente.ventana_activa = lambda: "YouTube - Google Chrome"

# limpiar cola de pruebas anteriores
agente._guardar_cola([])

try:
    # ---------- 1) profesor CAIDO ----------
    agente.guardar_config("127.0.0.1", 9)     # nadie escucha ahi
    print("1) config apuntando a un puerto muerto:",
          agente.cargar_config())

    estado = {"conexion": "", "ventana": "", "ultimo": ""}
    det = agente.detener_flag
    det.clear()
    h = threading.Thread(target=agente.hilo_captura,
                         args=(estado, det), daemon=True)
    h.start()
    time.sleep(5)
    det.set()
    h.join(timeout=6)

    n = agente.pendientes()
    print("   estado :", estado)
    print("   PENDIENTES (esperado >= 1):", n)
    print("   cola oculta:", agente.COLA_OCULTA)
    assert n >= 1, "no se guardo nada en la cola"

    # ---------- 2) el profesor VUELVE ----------
    agente.guardar_config(ip_ok, puerto_ok)
    print()
    print("2) config restaurada:", agente.cargar_config())

    quedan = agente.vaciar_cola()
    print("   quedan tras vaciar (esperado 0):", quedan)
    assert quedan == 0, "la cola no se vacio"

    # ---------- 3) llegó al profesor? ----------
    ip = agente.ip_local()
    acts = db.obtener_actividad(ip)
    mios = [a for a in acts if a.get("sesion_id")]
    print()
    if not mios:
        print("3) FALLO: el registro no llego al profesor")
    else:
        a = mios[0]
        seg = db.obtener_segundos(a)
        print("3) registro recuperado:")
        print("   ventana :", a.get("pagina") or a.get("aplicacion"))
        print("   tiempo  :", db.formatear_tiempo(seg), f"({seg} s)")
        print("   sesion  :", a.get("sesion_id"))
        ok = not a.get("en_curso") and 3 <= seg <= 10
        print()
        print("RESULTADO:", "OK" if ok else "REVISAR")

finally:
    # siempre restaurar
    agente.guardar_config(ip_ok, puerto_ok, arranque=original.get("arranque", True))
    print()
    print("config final:", agente.cargar_config())
    print("pendientes finales:", agente.pendientes())
