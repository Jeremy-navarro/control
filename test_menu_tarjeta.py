# -*- coding: utf-8 -*-
"""
Prueba del botón «⋯» de cada tarjeta (menú contextual).

Antes fallaba con: KeyError: 'cuerpo' (buscaba una clave que no existía).
Aquí NO se abre ningún menú en pantalla: tk_popup está anulado.
"""
from gui_app import AppColegio

app = AppColegio()
app.update()

if not app._tarjetas:
    print("FALLO: no hay tarjetas (no hay PCs en datos.json)")
    raise SystemExit(1)

ip = next(iter(app._tarjetas))
comp = app._tarjetas[ip]["comp"]
print(f"tarjeta probada: {comp['nombre']} ({ip})")

# anular el popup para que no se abra un menú encima de nada
app.menu_contexto.tk_popup = lambda *a, **k: None

# un botoncito cualquiera (para que winfo_rootx/y funcionen)
boton = app._tarjetas[ip]["tarjeta"]
boton.update_idletasks()

app._menu_desde_boton(ip, boton)
app.update()

ok = app._ctx_comp is not None and app._ctx_comp["ip"] == ip
print("_ctx_comp:", {k: app._ctx_comp.get(k) for k in ("ip", "nombre")}
      if app._ctx_comp else None)
print("ip_seleccionado:", app.ip_seleccionado)

app.destroy()
print()
print("RESULTADO:", "OK" if ok else "REVISAR")
