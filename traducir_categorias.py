import re
from pathlib import Path

ARCHIVO = Path("Actitud_Vlogs.m3u")

TRADUCCIONES = {
    "sports": "Deportes",
    "sport": "Deportes",
    "movies": "Películas",
    "movie": "Películas",
    "cinema": "Cine",
    "series": "Series",
    "entertainment": "Entretenimiento",
    "news": "Noticias",
    "kids": "Infantil",
    "children": "Infantil",
    "music": "Música",
    "documentary": "Documentales",
    "documentaries": "Documentales",
    "general": "General",
    "education": "Educación",
    "educational": "Educación",
    "religious": "Religión",
    "religion": "Religión",
    "lifestyle": "Estilo de vida",
    "cooking": "Cocina",
    "food": "Gastronomía",
    "travel": "Viajes",
    "comedy": "Comedia",
    "animation": "Animación",
    "anime": "Anime",
    "culture": "Cultura",
    "weather": "Clima",
    "business": "Negocios",
    "economy": "Economía",
    "science": "Ciencia",
    "technology": "Tecnología",
    "auto": "Automóviles",
    "automotive": "Automóviles",
    "family": "Familiar",
    "fashion": "Moda",
    "health": "Salud",
    "fitness": "Ejercicio",
    "history": "Historia",
    "nature": "Naturaleza",
    "outdoor": "Aire libre",
    "shop": "Compras",
    "shopping": "Compras",
    "legislative": "Legislativo",
    "government": "Gobierno",
    "politics": "Política",
    "public": "Públicos",
    "local": "Locales",
    "international": "Internacionales",
    "regional": "Regionales",
    "classic": "Clásicos",
    "classics": "Clásicos",
    "hobby": "Pasatiempos",
    "relax": "Relajación",
    "radio": "Radio",
    "adult": "Adultos",
    "xxx": "Adultos",
    "other": "Otros",
    "others": "Otros",
    "misc": "Varios",
    "undefined": "Sin categoría",
    "uncategorized": "Sin categoría",
    "unknown": "Sin categoría",
    "": "Sin categoría"
}

DESCONOCIDAS = set()
CATEGORIAS_ES = set(TRADUCCIONES.values())
TOTAL = 0

PATRON = re.compile(
    r'("[^"]*"|,)|(\bgroup-title\s*=\s*")([^"]*)(")',
    re.IGNORECASE
)

def traducir_categoria(categoria):
    partes = categoria.split(";")
    resultado = []

    for parte in partes:
        nombre = parte.strip()
        clave = nombre.casefold()

        if clave in TRADUCCIONES:
            resultado.append(TRADUCCIONES[clave])
        else:
            resultado.append(nombre)

            if nombre not in CATEGORIAS_ES:
                DESCONOCIDAS.add(nombre)

    return ";".join(resultado)


def traducir_linea(linea):
    global TOTAL

    if not linea.startswith("#EXTINF:"):
        return linea

    for coincidencia in PATRON.finditer(linea):

        if coincidencia.group(1) == ",":
            break

        if coincidencia.group(2) is None:
            continue

        original = coincidencia.group(3)
        traducida = traducir_categoria(original)

        if original != traducida:
            TOTAL += 1

            inicio, fin = coincidencia.span(3)

            return (
                linea[:inicio]
                + traducida
                + linea[fin:]
            )

        break

    return linea


def main():
    if not ARCHIVO.exists():
        raise FileNotFoundError(
            "No se encontró Actitud_Vlogs.m3u"
        )

    with ARCHIVO.open(
        "r", encoding="utf-8", newline=""
    ) as archivo:
        contenido = archivo.read()

    lineas = contenido.splitlines(keepends=True)

    resultado = "".join(
        traducir_linea(linea)
        for linea in lineas
    )

    if resultado != contenido:
        temporal = ARCHIVO.with_suffix(".tmp")

        with temporal.open(
            "w", encoding="utf-8", newline=""
        ) as archivo:
            archivo.write(resultado)

        temporal.replace(ARCHIVO)

    print("=" * 45)
    print("ACTITUD VLOGS IPTV AUTOLIST")
    print("Traducción automática de categorías")
    print("=" * 45)
    print(f"Canales con categorías traducidas: {TOTAL}")

    if DESCONOCIDAS:
        print("\nCategorías pendientes de traducción:")

        for categoria in sorted(DESCONOCIDAS):
            print(f" - {categoria}")

    print("\nTraducción finalizada correctamente.")


if __name__ == "__main__":
    main()
