# -*- coding: utf-8 -*-
"""
Prueba del servidor de órdenes del agente (puerto 5051).

SOLO se prueban comandos SEGUROS:
  - prueba    (ping)
  - pantalla  (captura real, inofensiva)
  - clave incorrecta -> debe rechazar
  - comando desconocido -> debe rechazar

NO se prueban bloquear / apagar / reiniciar (apagarían o bloquearían
esta PC).
"""
import base64
import io
import json
import threading
import time
import urllib.error
import urllib.request

import agente

CLAVE_OK = "water oposum"
CLAVE_MALA = "clave equivocada"
PUERTO = agente.PUERTO_COMANDOS


def post(comando, clave, timeout=15):
    cuerpo = json.dumps({"comando": comando, "clave": clave}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}/comando", data=cuerpo,
        headers={"Content-Type": "application/json"})
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


print(f"1) ip_hacia_profesor(): {agente.ip_hacia_profesor()}")
print(f"   ip_local()         : {agente.ip_local()}")

# --- arrancar el servidor de órdenes en un hilo ---
hilo = threading.Thread(target=agente.servidor_comandos, daemon=True)
hilo.start()
time.sleep(1.0)

# --- 2) clave CORRECTA + comando de prueba ---
codigo, datos = post("prueba", CLAVE_OK)
print(f"\n2) prueba con clave correcta -> HTTP {codigo} {datos}")
ok1 = codigo == 200 and datos.get("ok") is True

# --- 3) clave INCORRECTA debe fallar ---
codigo, datos = post("prueba", CLAVE_MALA)
print(f"3) prueba con clave mala     -> HTTP {codigo} {datos} (esperado 403)")
ok2 = codigo == 403 and datos.get("ok") is False

# --- 4) pantalla: debe devolver una imagen real ---
codigo, datos = post("pantalla", CLAVE_OK, timeout=20)
ok3 = False
if codigo == 200 and datos.get("ok") and datos.get("imagen"):
    crudo = base64.b64decode(datos["imagen"])
    from PIL import Image
    img = Image.open(io.BytesIO(crudo))
    print(f"4) pantalla -> HTTP {codigo}, JPEG de {len(crudo)//1024} KB "
          f"({img.size[0]}x{img.size[1]})")
    ok3 = img.size[0] > 100 and img.size[1] > 100
else:
    print(f"4) pantalla -> HTTP {codigo} {datos} (FALLO)")

# --- 5) comando desconocido ---
codigo, datos = post("formatear-disco", CLAVE_OK)
print(f"5) comando desconocido      -> HTTP {codigo} {datos} (esperado 400)")
ok4 = codigo == 400

print()
print("RESULTADO:", "OK" if all([ok1, ok2, ok3, ok4]) else "REVISAR")
print("(NO se probaron bloquear/apagar/reiniciar a proposito)")
