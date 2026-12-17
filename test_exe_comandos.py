# -*- coding: utf-8 -*-
"""Prueba end-to-end con el .exe real del agente (solo comandos SEGUROS)."""
import base64
import io
import json
import urllib.error
import urllib.request

from PIL import Image


def post(comando, clave, timeout=20):
    cuerpo = json.dumps({"comando": comando, "clave": clave}).encode()
    req = urllib.request.Request(
        "http://127.0.0.1:5051/comando", data=cuerpo,
        headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


cod, dat = post("prueba", "water oposum")
print("1) prueba      :", cod, dat)
ok1 = cod == 200 and dat.get("ok")

cod, dat = post("pantalla", "water oposum")
ok2 = False
if cod == 200 and dat.get("ok"):
    crudo = base64.b64decode(dat["imagen"])
    img = Image.open(io.BytesIO(crudo))
    print(f"2) pantalla    : HTTP {cod}, JPEG {len(crudo)//1024} KB {img.size}")
    ok2 = img.size[0] > 100
else:
    print("2) pantalla    : FALLO", cod, dat)

cod, dat = post("prueba", "clave mala")
print("3) clave mala  :", cod, dat, "(esperado 403)")
ok3 = cod == 403

print()
print("RESULTADO:", "OK" if all([ok1, ok2, ok3]) else "REVISAR")
print("(NO se probaron bloquear/apagar/reiniciar)")
