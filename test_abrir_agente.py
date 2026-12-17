# -*- coding: utf-8 -*-
"""
Prueba del flujo de APERTURA del agente (sin tocar la bandeja):

    cola.put("abrir")  ->  revisar_cola()  ->  pedir_clave()  ->  ventana

Comprueba que el cuadro de contraseña SALE EN PANTALLA (viewable) aunque
la ventana principal del agente esté OCULTA (withdrawn), que es como
arranca de verdad.
"""
import queue
import time
import tkinter as tk

import agente

cola = queue.Queue()
estado = {"conexion": "probando", "ventana": "", "ultimo": ""}
detener = agente.detener_flag

print("1) creando la interfaz del agente (arranca oculta)...")
raiz = agente.crear_interfaz(cola, estado, detener)
raiz.update()
print(f"   raiz state = {raiz.state()}  (esperado 'withdrawn')")

print("2) simulando el clic en la bandeja -> cola 'abrir'")
cola.put("abrir")

# dejar correr los after() de revisar_cola (cada 200 ms)
for _ in range(40):
    raiz.update()
    time.sleep(0.05)

toplevels = [w for w in raiz.winfo_children() if isinstance(w, tk.Toplevel)]
print(f"3) ventanas emergentes creadas: {len(toplevels)}  (esperado 1)")

ok = False
for t in toplevels:
    try:
        titulo = t.title()
    except Exception:
        titulo = "?"
    print(f"   - titulo={titulo!r}  viewable={t.winfo_viewable()}  "
          f"ismapped={t.winfo_ismapped()}  "
          f"geom={t.winfo_geometry()}  topmost={t.attributes('-topmost')}")
    if t.winfo_viewable() and "Contraseña" in titulo:
        ok = True

# segundo clic: NO debe abrir otro cuadro encima
cola.put("abrir")
for _ in range(10):
    raiz.update()
    time.sleep(0.05)
t2 = [w for w in raiz.winfo_children() if isinstance(w, tk.Toplevel)]
print(f"4) tras un 2do clic hay {len(t2)} cuadros (esperado 1: no se apilan)")

try:
    raiz.destroy()
except Exception:
    pass

print()
print("RESULTADO:", "OK" if (ok and len(t2) == 1) else "REVISAR")
