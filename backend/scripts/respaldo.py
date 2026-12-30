"""Respaldo y restauración. Desde backend/:
   python -m scripts.respaldo                 crea respaldos/AAAAMMDD_HHMM.jsonl.gz
   python -m scripts.respaldo restaurar ARCH  carga en una base cuyas tablas ya existen y están VACÍAS
El archivo contiene datos sensibles: guárdalo fuera del repositorio y en otro equipo o disco."""
import base64, gzip, json, sys, time
from pathlib import Path

from db import execute_read, transaccion


def codificar(v):
    return {"b64": base64.b64encode(v).decode()} if isinstance(v, (bytes, bytearray)) else str(v)


def respaldar():
    Path("respaldos").mkdir(exist_ok=True)
    destino = f"respaldos/{time.strftime('%Y%m%d_%H%M')}.jsonl.gz"
    with gzip.open(destino, "wt", encoding="utf-8") as z:
        for t in execute_read("SELECT table_name AS t FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE'"):
            inicio = 0
            while filas := execute_read(f"SELECT * FROM `{t['t']}` ORDER BY 1,2 LIMIT 20 OFFSET {inicio}"):
                for f in filas:
                    z.write(json.dumps([t["t"], f], default=codificar) + "\n")
                inicio += 20
    print("Respaldo creado:", destino)


def restaurar(archivo):
    with gzip.open(archivo, "rt", encoding="utf-8") as z:
        for linea in z:
            tabla, f = json.loads(linea)
            valores = [base64.b64decode(v["b64"]) if isinstance(v, dict) and set(v) == {"b64"} else v for v in f.values()]
            with transaccion() as cur:
                cur.execute(f"INSERT INTO `{tabla}` ({','.join(f'`{c}`' for c in f)}) VALUES ({','.join(['%s'] * len(f))})", valores)
    print("Restauración terminada")


if __name__ == "__main__":
    restaurar(sys.argv[2]) if sys.argv[1:2] == ["restaurar"] else respaldar()
