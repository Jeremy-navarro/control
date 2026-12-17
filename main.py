#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Punto de entrada principal para la aplicación de control de laboratorio escolar."""

import sys
import os

# Asegurar que el directorio actual sea el de la app para encontrar la BD relativa
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR and BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from gui_app import AppColegio


def main():
    app = AppColegio()
    app.mainloop()


if __name__ == "__main__":
    main()