"""Prueba del cálculo y la muestra del tiempo (segundos -> texto legible)."""
import database as db

print("=== formatear_tiempo ===")
for s in [0, 5, 45, 59, 60, 90, 1800, 3600, 4320, 7500, 0.4, 12.6]:
    print("  %8s s -> %s" % (s, db.formatear_tiempo(s)))

print()
print("=== sesiones: misma id actualiza, NO duplica ===")
ip = "10.0.0.99"
db.registrar_actividad_auto(ip, "YouTube - Google Chrome", 10,
                            sesion_id="abc123", parcial=True)
db.registrar_actividad_auto(ip, "YouTube - Google Chrome", 45,
                            sesion_id="abc123", parcial=True)
db.registrar_actividad_auto(ip, "YouTube - Google Chrome", 95,
                            sesion_id="abc123", parcial=True)
db.registrar_actividad_auto(ip, "YouTube - Google Chrome", 130,
                            sesion_id="abc123", parcial=False)
db.registrar_actividad_auto(ip, "Minecraft 1.20", 75,
                            sesion_id="def456", parcial=False)

acts = db.obtener_actividad(ip)
print("registros (esperado 2):", len(acts))
for a in acts:
    print("  %-20s | %-14s | en_curso=%s | seg=%s" % (
        a["aplicacion"],
        db.formatear_tiempo(db.obtener_segundos(a)),
        a["en_curso"],
        a["duracion_segundos"],
    ))

print()
print("=== registro viejo (solo 'duracion_minutos') ===")
print("  0.8 min  ->", db.formatear_tiempo(db.obtener_segundos(
    {"duracion_minutos": 0.8})))
print("  10.8 min ->", db.formatear_tiempo(db.obtener_segundos(
    {"duracion_minutos": 10.8})))

print()
print("=== limpiar datos de prueba ===")
import database
data = database._cargar()
data["actividades"].pop(ip, None)
data["computadoras"].pop(ip, None)
database._guardar(data)
print("OK, borrada la IP de prueba", ip)
