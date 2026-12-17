#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
SERVIDOR RECEPTOR DE AGENTES
Corre dentro de la PC del profesor (se inicia automáticamente al abrir
la aplicación). Escucha en el puerto 5050 lo que reportan los agentes
instalados en las PCs de los alumnos.
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from database import (registrar_actividad_auto, actualizar_ultimo_visto,
                      guardar_ip_retorno)

PUERTO = 5050


class _Manejador(BaseHTTPRequestHandler):

    def do_POST(self):
        try:
            largo = int(self.headers.get("Content-Length", 0))
            datos = json.loads(self.rfile.read(largo) or b"{}")
            ip = datos.get("ip") or self.client_address[0]
            titulo = datos.get("titulo", "")
            tipo = datos.get("tipo", "ventana")

            # IP por la que el profesor puede DEVOLVER órdenes al alumno
            # (ver pantalla / bloquear / apagar): la que usó para hablar.
            ip_retorno = str(datos.get("ip_retorno") or "")
            if ip_retorno:
                guardar_ip_retorno(ip, ip_retorno)

            # Tiempo: el agente manda SEGUNDOS (preciso).
            # Si algún agente viejo manda minutos, lo convertimos.
            if "duracion_seg" in datos:
                segundos = float(datos.get("duracion_seg", 0))
            else:
                segundos = float(datos.get("duracion_min", 0)) * 60

            sesion_id = str(datos.get("sesion_id", "") or "")
            parcial = bool(datos.get("parcial", False))

            if tipo != "heart" and titulo:
                # El alumno estuvo en esa ventana X tiempo -> registrar
                registrar_actividad_auto(ip, titulo, segundos,
                                        sesion_id=sesion_id, parcial=parcial)
            else:
                # Solo latido: actualizar "último visto"
                actualizar_ultimo_visto(ip)

            self._responder(200, b"OK")
        except Exception as e:
            print(f"[servidor] Error: {e}")
            self._responder(500, b"ERROR")

    def _responder(self, codigo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *args):
        pass  # silenciar logs en consola


def iniciar_servidor(puerto=PUERTO):
    """Arranca el servidor en un hilo (llamar con daemon=True)."""
    servidor = HTTPServer(("0.0.0.0", puerto), _Manejador)
    print(f"[servidor] Escuchando agentes en el puerto {puerto}")
    servidor.serve_forever()
