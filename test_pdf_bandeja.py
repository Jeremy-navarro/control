# -*- coding: utf-8 -*-
"""
Prueba de los dos arreglos:
  1) Exportar PDF y TXT desde la interfaz (antes: AttributeError con tk.filedialog)
  2) La bandeja: un clic izquierdo debe encolar "abrir" (antes: doble clic roto)

NO se abre ningún diálogo real: el selector de archivo está simulado.
"""
import os
import queue
import tempfile

import agente
import gui_app

# ------------------------------------------------------------------
# 1) PDF y TXT
# ------------------------------------------------------------------
print("=== 1) exportar PDF / TXT desde la interfaz ===")
app = gui_app.AppColegio()
app.update()

app.ip_seleccionado = "192.168.0.104"

tmp = tempfile.mkdtemp()
ruta_pdf = os.path.join(tmp, "informe.pdf")
ruta_txt = os.path.join(tmp, "informe.txt")

# Simular que el usuario elige el archivo (sin abrir el cuadro de dialogo)
gui_app.filedialog.asksaveasfilename = lambda **kw: ruta_pdf
app._exportar_pdf()
ok_pdf = os.path.exists(ruta_pdf) and os.path.getsize(ruta_pdf) > 1000
print(f"  PDF  : {ruta_pdf}")
print(f"         existe={os.path.exists(ruta_pdf)}  "
      f"tamano={os.path.getsize(ruta_pdf) if os.path.exists(ruta_pdf) else 0} bytes"
      f"  -> {'OK' if ok_pdf else 'FALLO'}")

# el TXT usa la misma funcion con otro defaultextension
gui_app.filedialog.asksaveasfilename = lambda **kw: ruta_txt
app._exportar_txt()
ok_txt = os.path.exists(ruta_txt) and os.path.getsize(ruta_txt) > 100
print(f"  TXT  : existe={os.path.exists(ruta_txt)}  "
      f"tamano={os.path.getsize(ruta_txt) if os.path.exists(ruta_txt) else 0} bytes"
      f"  -> {'OK' if ok_txt else 'FALLO'}")

app.destroy()

# ------------------------------------------------------------------
# 2) Bandeja: clic izquierdo == invocar el item por defecto del menu
# ------------------------------------------------------------------
print()
print("=== 2) bandeja: clic izquierdo -> 'abrir' ===")
cola = queue.Queue()
icono = agente.crear_bandeja(cola, None)
if icono is None:
    print("  FALLO: no se pudo crear el icono (falta icono_colegio.ico)")
    ok_clic = False
else:
    print(f"  titulo : {icono.title}")
    items = [str(i) for i in icono.menu]
    print(f"  menu   : {items}")
    # pystray hace exactamente esto en WM_LBUTTONUP: Icon.__call__() ->
    # Menu.__call__() -> item por defecto
    icono._menu(icono)
    try:
        accion = cola.get_nowait()
    except queue.Empty:
        accion = None
    print(f"  clic izquierdo encola -> {accion!r}  (esperado 'abrir')")
    ok_clic = accion == "abrir"

    # clic derecho: el item «Abrir» del menu debe hacer lo mismo
    for it in icono.menu.items:
        if str(it) == "Abrir":
            it(icono)
    print(f"  menu 'Abrir' encola   -> {cola.get_nowait()!r}")
    ok_menu = True

print()
print("RESULTADO:", "OK" if (ok_pdf and ok_txt and ok_clic) else "REVISAR")
print("(no se pidio ninguna contraseña ni se abrio la interfaz)")
