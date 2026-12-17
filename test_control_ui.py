# -*- coding: utf-8 -*-
"""
Prueba de la UI de CONTROL REMOTO del monitor (solo "Ver pantalla").

- Arranca el servidor de órdenes del agente (puerto 5051) en un hilo.
- Abre el Monitor en vivo, selecciona la PC y pulsa "Ver pantalla"
  por código (igual que el botón).
- Comprueba que la ventana muestra la captura.

NO se pulsa bloquear/apagar/reiniciar.
"""
import threading
import time
import tkinter as tk
from tkinter import ttk

import agente
import database as db
from gui_app import AppColegio

# receptor de órdenes del agente (como si estuviera en la PC del alumno)
threading.Thread(target=agente.servidor_comandos, daemon=True).start()
time.sleep(1.0)

app = AppColegio()
app.update()

app._monitor_en_vivo()
app.update()

tree = app._monitor_tree
filas = tree.get_children()
print("filas del monitor:", len(filas))
if not filas:
    print("FALLO: no hay PCs en el monitor")
    app.destroy()
    raise SystemExit(1)

# contraseña ya conocida (para que no salte el cuadro de dialogo)
app._clave_agente = "water oposum"

# seleccionar la primera fila y pulsar "Ver pantalla"
tree.selection_set(filas[0])
print("PC seleccionada:", tree.item(filas[0], "values")[0],
      "| ip:", tree.item(filas[0], "values")[1])

app._ctrl_monitor("pantalla")   # igual que el boton

# dejar que pida y pinte la imagen un par de veces
for _ in range(30):
    app.update()
    time.sleep(0.2)

win = getattr(app, "ventana_pantalla", None)
ok_ventana = win is not None and win.winfo_exists()
print("ventana de pantalla abierta:", ok_ventana)

hay_imagen = False
if ok_ventana:
    def buscar_label(w):
        global hay_imagen
        for c in w.winfo_children():
            if isinstance(c, tk.Label) and getattr(c, "image", None):
                hay_imagen = True
            buscar_label(c)
    buscar_label(win)
    print("imagen pintada:", hay_imagen)

# comprobar que el mapa de filas apunta a la PC correcta
# (los id cambian en cada refresco: usar la seleccion ACTUAL)
sel = tree.selection()
f = app._mapa_monitor.get(sel[0]) if sel else None
print("mapa fila:", {k: f.get(k) for k in ("ip", "ip_retorno", "nombre")} if f else None)

app.destroy()
print()
print("RESULTADO:", "OK" if (ok_ventana and hay_imagen and f) else "REVISAR")
print("(no se probaron bloquear/apagar/reiniciar)")
