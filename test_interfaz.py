# -*- coding: utf-8 -*-
"""Muestra cómo queda la tabla de actividades en la interfaz del profesor."""
import tkinter as tk

from gui_app import AppColegio

app = AppColegio()
app.update()

ip = "192.168.0.104"
app._ver_actividad_ventana(ip, "PC-prueba")
app.update()

# localizar el Treeview de la ventana de actividad
def buscar(w):
    out = []
    for c in w.winfo_children():
        if isinstance(c, tk.ttk.Treeview):
            out.append(c)
        out += buscar(c)
    return out

tablas = buscar(app)
if not tablas:
    print("FALLO: no encontre la tabla")
else:
    tree = tablas[-1]
    print("columnas:", tree["columns"])
    print()
    filas = tree.get_children()
    print(f"--- {len(filas)} filas (ultimas 8) ---")
    for f in filas[-8:]:
        v = tree.item(f, "values")
        print("  %-20s | %-22s | %-14s | %s" % (v[0], v[1], v[3], v[4]))

    # buscar la etiqueta de resumen
    def labels(w, out):
        for c in w.winfo_children():
            if isinstance(c, tk.Label) and "Tiempo total" in str(c.cget("text")):
                out.append(c.cget("text"))
            labels(c, out)
        return out
    print()
    print("resumen:", labels(app, []))

app.destroy()
print()
print("OK")
