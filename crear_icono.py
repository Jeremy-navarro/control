# -*- coding: utf-8 -*-
"""Genera icono_colegio.ico (monitor + punto verde de grabacion) para los .exe."""
from PIL import Image, ImageDraw

T = 256
img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Fondo redondeado azul
d.rounded_rectangle([8, 8, T - 8, T - 8], radius=48, fill=(29, 78, 216, 255))

# Monitor (marco blanco)
d.rounded_rectangle([44, 56, 212, 168], radius=12, fill=(255, 255, 255, 255))
# Pantalla
d.rounded_rectangle([56, 68, 200, 156], radius=6, fill=(15, 23, 42, 255))
# Base del monitor
d.rectangle([112, 168, 144, 196], fill=(255, 255, 255, 255))
d.rounded_rectangle([88, 196, 168, 214], radius=8, fill=(255, 255, 255, 255))

# Grafico de barras dentro de la pantalla (actividad)
barras = [(72, 130, 92, 146), (100, 112, 120, 146), (128, 96, 148, 146),
          (156, 80, 176, 146)]
for x0, y0, x1, y1 in barras:
    d.rectangle([x0, y0, x1, y1], fill=(52, 211, 153, 255))

# Punto verde de "grabando" en la esquina
d.ellipse([176, 36, 220, 80], fill=(34, 197, 94, 255), outline=(255, 255, 255, 255), width=6)

img.save("icono_colegio.ico",
         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                (128, 128), (256, 256)])
print("icono_colegio.ico creado")
