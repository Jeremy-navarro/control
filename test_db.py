#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Prueba de la capa de base de datos (sin GUI)."""

import sqlite3
import os
import tempfile

# Usamos una BD temporal para no tocar la real
DB_PATH = os.path.join(tempfile.gettempdir(), "test_colegio.db")

# Importamos el módulo database pero redefinimos DB_PATH a la temporal
import database
database.DB_PATH = DB_PATH

# Inicializar base
database.init_db()

# 1. Agregar una computadora con grupo
ip = "192.168.1.10"
nombre = "PC-Alumno-1"
grupo = "fila_izquierda"
database.agregar_computadora(ip, nombre, grupo)
print("OK - Computadora agregada con grupo:", grupo)

# 2. Ver que se recuperó el grupo
comps = database.obtener_computadoras()
for c in comps:
    print(f"   IP: {c['ip']} | Nombre: {c['nombre']} | Grupo: {c['grupo']}")

# 3. Registrar una actividad en JSON
app = "Chrome"
pagina = "youtube.com"
duracion = 15
notas = "Miraba videos de música"
database.registrar_a_json(ip, app, pagina, duracion, notas)
print("OK - Actividad registrada en JSON.")

# 4. Recuperar y mostrar la actividad
acts = database.obtener_de_json(ip)
print("   Actividades encontradas:")
for a in acts:
    print(f"     Fecha: {a['fecha']}, App: {a['aplicacion']}, Web: {a['pagina']}, "
          f"Duración: {a['duracion_minutos']} min, Notas: {a['notas']}")

# 5. Generar informe en texto y mostrarlo (resumido)
informe = database.generar_texto_informe(ip)
print("OK - Informe generado (primeras 3 líneas):")
print("\n".join(informe.splitlines()[:3]))

# Limpiar
database.eliminar_computadora(ip)
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
if os.path.exists(database.JSON_PATH):
    os.remove(database.JSON_PATH)

print("\nPrueba completada sin errores.")