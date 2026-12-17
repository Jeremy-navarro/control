# -*- coding: utf-8 -*-
"""Prueba del monitor en vivo (datos + ventana de la interfaz)."""
import tkinter as tk
from tkinter import ttk

import database as db
from gui_app import AppColegio

ip = "192.168.0.104"
SID = "monitorTEST"

# simular que esa PC tiene algo abierto AHORA
db.registrar_actividad_auto(ip, "YouTube - Google Chrome", 120,
                            sesion_id=SID, parcial=True)

print("=== obtener_en_vivo() ===")
for f in db.obtener_en_vivo():
    if f["ip"] != ip:
        continue
    print("  PC       :", f["nombre"], "|", f["ip"], "|", f["grupo"])
    print("  en_linea :", f["en_linea"], "| visto", db.formatear_hace(f["hace"]))
    print("  abriendo :", f["ventana"])
    print("  lleva    :", db.formatear_hace(f["desde"]))

print()
print("=== ventana del monitor ===")
app = AppColegio()
app.update()

app._monitor_en_vivo()
app.update()

vent = app.ventana_monitor
try:
    print("titulo:", app.notebook.tab(vent, "text"))
except Exception:
    print("titulo: (pestaña)")

def buscar_tree(w, out):
    for c in w.winfo_children():
        if isinstance(c, ttk.Treeview):
            out.append(c)
        buscar_tree(c, out)
    return out

trees = buscar_tree(vent, [])
if not trees:
    print("FALLO: no hay tabla")
else:
    tree = trees[0]
    print("columnas:", tree["columns"])
    filas = tree.get_children()
    print(f"--- {len(filas)} filas ---")
    for f in filas:
        v = tree.item(f, "values")
        print("  %-16s | %-14s | %-13s | %-16s | %-22s | %-10s" %
              (v[0], v[1], v[3], v[4], v[5], v[6]))
    etiquetas = [c.cget("text") for c in vent.winfo_children()
                 if isinstance(c, tk.Label)]
    print("pie:", etiquetas)

app.destroy()

# limpiar la sesión de prueba
data = db._cargar()
if ip in data["actividades"]:
    data["actividades"][ip] = [a for a in data["actividades"][ip]
                               if a.get("sesion_id") != SID]
    db._guardar(data)
print()
print("OK (registro de prueba borrado)")
