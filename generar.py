
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
SOURCES = BASE / "fuentes.txt"
HIDDEN = BASE / "ocultos.txt"
OUTPUT = BASE / "Actitud_Vlogs.m3u"


def download(url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ActitudVlogs-M3U-AutoList/2.0"
        }
    )

    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read().decode(
            "utf-8-sig",
            errors="replace"
        )


def load_hidden():
    if not HIDDEN.exists():
        return set()

    return {
        line.strip()
        for line in HIDDEN.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def main():
    entries = {}
    errors = []

    hidden_urls = load_hidden()

    sources = [
        line.strip()
        for line in SOURCES.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]

    print(f"Canales ocultos: {len(hidden_urls)}")

    for source in sources:
        if "=" not in source:
            continue

        name, url = source.split("=", 1)
        print(f"Descargando: {name}")

        try:
            content = download(url.strip())
            pending = []

            for line in content.splitlines():
                line = line.strip()

                if not line:
                    continue

                if line.startswith("#EXTM3U"):
                    continue

                if line.startswith("#EXTINF:"):
                    pending = [line]

                elif line.startswith("#"):
                    if pending:
                        pending.append(line)

                elif line.startswith(("http://", "https://")):
                    if (
                        pending
                        and line not in hidden_urls
                        and line not in entries
                    ):
                        entries[line] = pending[:]

                    pending = []

        except Exception as error:
            errors.append(f"{name}: {error}")
            print(f"ERROR: {error}")

    if not entries:
        raise RuntimeError(
            "No se encontraron transmisiones disponibles "
            "después de aplicar las exclusiones."
        )

    output = ["#EXTM3U"]

    for url, metadata in entries.items():
        output.extend(metadata)
        output.append(url)

    OUTPUT.write_text(
        "\n".join(output) + "\n",
        encoding="utf-8"
    )

    print("\n========== RESULTADO ==========")
    print(f"Enlaces únicos: {len(entries)}")
    print(f"Direcciones ocultas: {len(hidden_urls)}")
    print(f"Archivo generado: {OUTPUT.name}")
    print(f"Fuentes con errores: {len(errors)}")

    for error in errors:
        print(error)


if __name__ == "__main__":
    main()
