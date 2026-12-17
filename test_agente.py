# -*- coding: utf-8 -*-
"""Prueba rapida del agente: simula 3 cambios de ventana y captura errores."""
import traceback

import agente  # noqa: E402

estado = {"conexion": "", "ventana": "", "ultimo": ""}

try:
    agente.hilo_captura(estado, agente.detener_flag, en_prueba=True)
except Exception:
    traceback.print_exc()

print("estado final:", estado)
print("fin de la prueba")
