
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = Path(__file__).resolve().parent

PLAYLIST = BASE / "Actitud_Vlogs.m3u"
FAILED = BASE / "Fallidos.m3u"
STATE = BASE / "historial_fallos.json"
REPORT = BASE / "Informe_Depuracion.txt"

MAX_FAILURES = 3
MAX_WORKERS = 20
TIMEOUT = 15

# Errores que pueden justificar una exclusion
DEFINITIVE_ERRORS = (401, 403, 404, 410)


def read_playlist(path):
    if not path.exists():
        return []

    lines = path.read_text(
        encoding="utf-8-sig",
        errors="replace"
    ).splitlines()

    entries = []
    metadata = []

    for line in lines:
        line = line.strip()

        if not line or line == "#EXTM3U":
            continue

        if line.startswith("#"):
            metadata.append(line)

        elif line.startswith(("http://", "https://")):
            entries.append({
                "url": line,
                "metadata": metadata[:]
            })
            metadata = []

    return entries


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            print("Aviso: historial no legible. Se inicia uno nuevo.")

    return {}


def check_url(url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ActitudVlogs-M3U-AutoList/2.0",
            "Range": "bytes=0-4095"
        }
    )

    try:
        with urllib.request.urlopen(
            request, timeout=TIMEOUT
        ) as response:

            status = response.status
            content = response.read(4096)

        if not content:
            return "unknown", f"HTTP {status}: respuesta vacia"

        if content.lstrip().lower().startswith(
            (b"<!doctype html", b"<html")
        ):
            return "unknown", "Respuesta HTML, no es prueba de video"

        return "ok", f"HTTP {status}: contenido recibido"

    except urllib.error.HTTPError as error:
        if error.code in DEFINITIVE_ERRORS:
            return "failed", f"HTTP {error.code}"

        return "unknown", f"HTTP {error.code}: revisar manualmente"

    except Exception as error:
        return "unknown", f"Error temporal: {error}"


def write_playlist(path, entries):
    output = ["#EXTM3U"]

    for item in entries:
        output.extend(item["metadata"])
        output.append(item["url"])

    path.write_text(
        "\n".join(output) + "\n",
        encoding="utf-8"
    )


def main():
    # Leer ambas listas antes de modificarlas.
    entries = read_playlist(PLAYLIST)
    previous_failed = read_playlist(FAILED)

    # Recuperar tambien los canales excluidos anteriormente.
    combined = {}
    for item in entries + previous_failed:
        combined.setdefault(item["url"], item)

    entries = list(combined.values())

    if not entries:
        raise RuntimeError("No hay canales para comprobar.")

    state = load_state()
    results = {}

    print(f"Comprobando {len(entries)} transmisiones...")

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {
            pool.submit(check_url, item["url"]): item["url"]
            for item in entries
        }

        for future in as_completed(futures):
            url = futures[future]

            try:
                results[url] = future.result()
            except Exception as error:
                results[url] = ("unknown", str(error))

    active = []
    removed = []
    report = [
        "ACTITUD VLOGS - INFORME DE DEPURACION",
        time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        ""
    ]

    for item in entries:
        url = item["url"]
        status, detail = results[url]

        record = state.get(url, {"failures": 0})

        if status == "ok":
            record = {"failures": 0}
            active.append(item)

        elif status == "failed":
            record["failures"] = record.get("failures", 0) + 1
            record["last_error"] = detail

            if record["failures"] >= MAX_FAILURES:
                removed.append(item)
            else:
                active.append(item)

        else:
            # No eliminar por errores temporales o ambiguos.
            active.append(item)

        state[url] = record

        if status != "ok":
            report.append(
                f"{status.upper()} | "
                f"{record.get('failures', 0)}/3 | "
                f"{url} | {detail}"
            )

    write_playlist(PLAYLIST, active)
    write_playlist(FAILED, removed)

    STATE.write_text(
        json.dumps(state, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    report.extend([
        "",
        f"Total comprobado: {len(entries)}",
        f"Conservados: {len(active)}",
        f"Excluidos: {len(removed)}",
        f"Errores no concluyentes: "
        f"{sum(1 for status, _ in results.values() if status == 'unknown')}"
    ])

    REPORT.write_text(
        "\n".join(report) + "\n",
        encoding="utf-8"
    )

    print("\n".join(report))


if __name__ == "__main__":
    main()
