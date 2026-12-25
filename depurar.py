
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = Path(__file__).resolve().parent
INPUT = BASE / "Actitud_Vlogs.m3u"
OUTPUT = BASE / "Actitud_Vlogs.m3u"
FAILED = BASE / "Fallidos.m3u"
STATE = BASE / "historial_fallos.json"
REPORT = BASE / "Informe_Depuracion.txt"

MAX_FAILURES = 3
MAX_WORKERS = 20
TIMEOUT = 12

def read_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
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
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            status = response.status
            content = response.read(4096)

        if status in (200, 206) and b"#EXTM3U" in content:
            return "ok", f"HTTP {status}: manifiesto HLS recibido"

        return "unknown", f"HTTP {status}: respuesta no concluyente"

    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            return "failed", f"HTTP {error.code}: recurso no encontrado"

        return "unknown", f"HTTP {error.code}: acceso o respuesta no concluyente"

    except Exception as error:
        return "unknown", f"Error temporal o de conexión: {error}"

def parse_playlist(path):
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

def main():
    if not INPUT.exists():
        raise FileNotFoundError("No existe Actitud_Vlogs.m3u")

    entries = parse_playlist(INPUT)
    state = read_state()

    results = {}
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
        "INFORME DE DEPURACION - ACTITUD VLOGS",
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
            # Los errores ambiguos no provocan eliminacion.
            active.append(item)

        state[url] = record

        if status == "failed":
            report.append(
                f"FALLO {record.get('failures', 0)}/"
                f"{MAX_FAILURES} - {url} - {detail}"
            )

    def write_playlist(path, items):
        output = ["#EXTM3U"]

        for item in items:
            output.extend(item["metadata"])
            output.append(item["url"])

        path.write_text(
            "\n".join(output) + "\n",
            encoding="utf-8"
        )

    write_playlist(OUTPUT, active)
    write_playlist(FAILED, removed)

    STATE.write_text(
        json.dumps(state, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    report.extend([
        "",
        f"Total revisado: {len(entries)}",
        f"Conservados: {len(active)}",
        f"Excluidos: {len(removed)}",
        f"Comprobaciones no concluyentes: "
        f"{sum(1 for s, _ in results.values() if s == 'unknown')}"
    ])

    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print("\n".join(report))

if __name__ == "__main__":
    main()
