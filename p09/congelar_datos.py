"""Congela los datos del proyecto Ajedrez para que el tablero y el cuaderno no dependan de la red.

Uso, desde la raíz de tu repositorio:
    python congelar_datos.py

Qué hace:
  1. Baja el mes de enero de 2013 de Lichess con `descargar("ajedrez")` del curso (que ya deja su copia
     congelada en datos/cache/, con fecha y MD5).
  2. Guarda en tablero/datos/ajedrez_congelado.csv.gz solo las columnas que usa el tablero. No lleva nombres
     de jugadores ni nada que se conozca después de empezar la partida.
  3. Escribe tablero/datos/procedencia.json con la fuente, la licencia, el número de filas y la huella MD5.

Si el repositorio no trae la carpeta `taller/` del curso, el script la clona (igual que la celda de arranque).
"""
import datetime
import hashlib
import json
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parent
SALIDA = RAIZ / "tablero" / "datos"
COLUMNAS = ["evento", "fecha", "elo_blancas", "elo_negras", "control", "resultado"]


def buscar_taller():
    for carpeta in [pathlib.Path.cwd(), RAIZ, *RAIZ.parents]:
        if (carpeta / "taller" / "datos.py").exists():
            return carpeta
    subprocess.run(["git", "clone", "-q", "https://github.com/cmorregof/taller-cd-ml-2026-2.git",
                    str(RAIZ / "taller-cd-ml-2026-2")], check=True)
    return RAIZ / "taller-cd-ml-2026-2"


sys.path.insert(0, str(buscar_taller()))
from taller import descargar  # noqa: E402

df = descargar("ajedrez")
faltan = [c for c in COLUMNAS if c not in df.columns]
if faltan:
    sys.exit(f"Faltan columnas en el dato descargado: {faltan}")

SALIDA.mkdir(parents=True, exist_ok=True)
archivo = SALIDA / "ajedrez_congelado.csv.gz"
# mtime=0 hace que el .gz sea idéntico byte a byte entre corridas: la huella MD5 solo cambia si cambian los datos.
df[COLUMNAS].to_csv(archivo, index=False, compression={"method": "gzip", "mtime": 0})
md5 = hashlib.md5(archivo.read_bytes()).hexdigest()

procedencia = {
    "fuente": "Base de datos abierta de Lichess, partidas clasificadas de enero de 2013",
    "url": "https://database.lichess.org",
    "licencia": "CC0",
    "filas": int(len(df)),
    "columnas": COLUMNAS,
    "archivo": str(archivo.relative_to(RAIZ)),
    "md5": md5,
    "congelado_el": datetime.date.today().isoformat(),
}
(SALIDA / "procedencia.json").write_text(json.dumps(procedencia, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"{len(df):,} filas guardadas en {archivo}")
print("MD5:", md5)
