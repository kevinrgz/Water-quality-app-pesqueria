"""Carga `webapp/.env` si existe, antes de que nadie lea el entorno.

Sin esto hay que exportar las variables en cada terminal y en cada arranque,
y a la tercera vez alguien las deja escritas en un sitio que acaba en el
repositorio. Con un `.env` —que está en `.gitignore`— se ponen una vez.

El entorno de verdad **gana** sobre el archivo: en un despliegue las
variables las pone la plataforma, y un `.env` olvidado en la imagen no debe
pisarlas.
"""
from __future__ import annotations

import os
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / ".env"

# Un lector propio en vez de python-dotenv: son quince líneas, y así el
# despliegue no necesita un paquete más solo para esto.
def cargar(ruta: Path = RUTA) -> list[str]:
    """Mete en el entorno lo que haya en el archivo. Devuelve qué claves puso."""
    if not ruta.exists():
        return []
    puestas = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        clave, valor = clave.strip(), valor.strip()
        # Las comillas son del formato del archivo, no del valor. Una clave de
        # cuenta de servicio entrecomillada y sin desentrecomillar no parsea.
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if clave and clave not in os.environ:
            os.environ[clave] = valor
            puestas.append(clave)
    return puestas


def escribir(valores: dict[str, str], ruta: Path = RUTA) -> None:
    """Guarda o actualiza claves en el archivo, dejando el resto como estaba."""
    lineas: list[str] = []
    vistas: set[str] = set()
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            clave = linea.split("=", 1)[0].strip()
            if clave in valores:
                lineas.append(f"{clave}={valores[clave]}")
                vistas.add(clave)
            else:
                lineas.append(linea)
    for clave, valor in valores.items():
        if clave not in vistas:
            lineas.append(f"{clave}={valor}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    # Solo el dueño: aquí dentro puede ir una clave privada.
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        pass        # en Windows no siempre aplica; el .gitignore sigue valiendo
