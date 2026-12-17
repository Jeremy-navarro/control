from dataclasses import dataclass
from typing import Optional, List


@dataclass
class Computadora:
    ip: str
    nombre: str
    grupo: str = "Sin grupo"
    ultimo_visto: Optional[str] = None


@dataclass
class Actividad:
    id: Optional[int] = None
    ip: str = ""
    fecha: str = ""
    aplicacion: str = ""
    pagina: str = ""
    duracion_minutos: int = 0
    notas: str = ""