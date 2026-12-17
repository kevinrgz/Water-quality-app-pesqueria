"""Deja Earth Engine listo, y lo comprueba de verdad antes de decir que sí.

    python configurar_gee.py                      diagnostico
    python configurar_gee.py --proyecto ee-xxxx   usa tus credenciales locales
    python configurar_gee.py --clave clave.json   usa una cuenta de servicio

Guarda lo que haga falta en `webapp/.env`, que esta en `.gitignore`, y
termina pidiendo una capa real sobre el Pesqueria: si eso sale, funciona.

Nunca imprime la clave. Solo dice de donde la leyo y si sirvio.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
logging.disable(logging.CRITICAL)      # el traceback no aporta nada aqui

from backend import config  # noqa: E402

OK, MAL, AVISO = "  [ok]  ", "  [--]  ", "  [!]   "


def diagnostico() -> dict:
    config.cargar()
    ee_cred = Path.home() / ".config" / "earthengine" / "credentials"
    d = {
        "env": Path(config.RUTA).exists(),
        "sa": bool(os.environ.get("GEE_SERVICE_ACCOUNT")
                   and os.environ.get("GEE_CREDENTIALS")),
        "proyecto": os.environ.get("GEE_PROJECT"),
        "cred_usuario": ee_cred.exists(),
        "cred_con_proyecto": False,
    }
    if d["cred_usuario"]:
        try:
            datos = json.loads(ee_cred.read_text(encoding="utf-8"))
            d["cred_con_proyecto"] = bool(datos.get("project"))
        except Exception:
            pass
    return d


def contar(d: dict) -> None:
    print("\nQue hay en esta maquina")
    print((OK if d["env"] else MAL) + f"webapp/.env  ({config.RUTA})")
    print((OK if d["sa"] else MAL) + "GEE_SERVICE_ACCOUNT + GEE_CREDENTIALS")
    print((OK if d["proyecto"] else MAL) +
          f"GEE_PROJECT{' = ' + d['proyecto'] if d['proyecto'] else ''}")
    print((OK if d["cred_usuario"] else MAL) +
          "credenciales de usuario (~/.config/earthengine/credentials)")
    if d["cred_usuario"] and not d["cred_con_proyecto"]:
        print(AVISO + "esas credenciales no traen proyecto, y Earth Engine lo exige")


def comprobar() -> bool:
    """Conecta y pide una capa de verdad. Dos cosas distintas."""
    from backend import gee
    gee._estado = None                  # que no reuse un intento anterior

    print("\nComprobando")
    ok, motivo = gee.disponible()
    if not ok:
        print(MAL + f"no conecta: {motivo}")
        return False
    print(OK + "conecta con Earth Engine")

    # Conectar no es poder: la cuenta puede entrar y no tener acceso a
    # Sentinel-2, o el proyecto no tener la API habilitada. Se pide una capa.
    try:
        d = gee.teselas("NDWI", "2019-01-01", "2019-02-15")
    except Exception as e:
        print(MAL + f"conecta pero no da capas: {type(e).__name__}")
        return False
    if d.get("vacio"):
        print(AVISO + "la peticion funciono pero no hubo escenas en ese periodo")
        return True
    print(OK + f"capa NDWI servida: {d['escenas']} escenas sobre el Pesqueria")
    return True


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--proyecto", help="id de un proyecto de Google Cloud con la "
                                      "API de Earth Engine habilitada")
    p.add_argument("--clave", help="ruta al JSON de una cuenta de servicio")
    a = p.parse_args()

    if a.clave:
        ruta = Path(a.clave).expanduser()
        if not ruta.exists():
            print(MAL + f"no existe: {ruta}")
            return 2
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except Exception:
            print(MAL + "ese archivo no es JSON valido")
            return 2
        if datos.get("type") != "service_account" or not datos.get("client_email"):
            print(MAL + "ese JSON no es una clave de cuenta de servicio")
            return 2
        # En una sola linea: el .env es linea a linea y una clave privada trae
        # saltos dentro.
        config.escribir({"GEE_SERVICE_ACCOUNT": datos["client_email"],
                         "GEE_CREDENTIALS": json.dumps(datos, separators=(",", ":"))})
        os.environ["GEE_SERVICE_ACCOUNT"] = datos["client_email"]
        os.environ["GEE_CREDENTIALS"] = json.dumps(datos, separators=(",", ":"))
        print(OK + f"cuenta de servicio guardada en {config.RUTA}")
        print(OK + f"proyecto de la clave: {datos.get('project_id', '(sin project_id)')}")

    elif a.proyecto:
        config.escribir({"GEE_PROJECT": a.proyecto})
        os.environ["GEE_PROJECT"] = a.proyecto
        print(OK + f"GEE_PROJECT = {a.proyecto}, guardado en {config.RUTA}")

    d = diagnostico()
    contar(d)

    if not (d["sa"] or d["proyecto"] or a.clave or a.proyecto):
        print("""
Falta decirle con que entrar. Dos caminos:

  1. Ya tienes credenciales de usuario, solo falta el proyecto:
       python configurar_gee.py --proyecto TU-PROYECTO
     El id esta en console.cloud.google.com, arriba, en el selector de
     proyecto. Tiene que tener habilitada la API de Earth Engine.

  2. La misma cuenta de servicio que usa la app desplegada de Streamlit.
     Esta en los secretos de la app, bajo [gee]. Baja ese JSON a un archivo y:
       python configurar_gee.py --clave ruta/al/archivo.json

El archivo .env esta en .gitignore, asi que no se sube al repositorio.""")
        return 1

    return 0 if comprobar() else 1


if __name__ == "__main__":
    raise SystemExit(main())
