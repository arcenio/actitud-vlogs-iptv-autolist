import re
import json
import time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlencode

ARCHIVO = Path("Actitud_Vlogs.m3u")
CACHE = Path("traducciones_cache.json")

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
    "wildlife": "Vida silvestre",
    "adventure": "Aventura",
    "animation": "Animación",
    "reality": "Telerrealidad",
    "variety": "Variedades",
    "public affairs": "Asuntos públicos",
    "community": "Comunidad",
    "action": "Acción",
    "drama": "Drama",
    "horror": "Terror",
    "romance": "Romance",
    "gaming": "Videojuegos",
    "esports": "Deportes electrónicos",
    "football": "Fútbol",
    "soccer": "Fútbol",
    "baseball": "Béisbol",
    "basketball": "Baloncesto",
    "tennis": "Tenis",
    "boxing": "Boxeo",
    "": "Sin categoría"
}

ESPANOL = {
    valor.casefold(): valor
    for valor in TRADUCCIONES.values()
}

PATRON = re.compile(
    r'("[^"]*"|,)|(\bgroup-title\s*=\s*")([^"]*)(")',
    re.IGNORECASE
)

MEMORIA = {}
PENDIENTES = set()
INTENTADAS = set()

TOTAL = 0
NUEVAS = 0
CONSULTAS = 0
FALLOS = 0

MAX_CONSULTAS = 30
MAX_FALLOS = 3


def traduccion_valida(texto):
    return (
        isinstance(texto, str)
        and bool(texto.strip())
        and not any(
            caracter in texto
            for caracter in ['"', "\r", "\n", ";"]
        )
    )


def cargar_cache():
    global MEMORIA

    if CACHE.exists():
        try:
            datos = json.loads(
                CACHE.read_text(encoding="utf-8")
            )

            if isinstance(datos, dict):
                MEMORIA = {
                    clave: valor
                    for clave, valor in datos.items()
                    if traduccion_valida(valor)
                }

        except Exception as error:
            print(f"No se pudo leer la caché: {error}")


def guardar_cache():
    temporal = CACHE.with_suffix(".tmp")

    temporal.write_text(
        json.dumps(
            MEMORIA,
            ensure_ascii=False,
            indent=2,
            sort_keys=True
        ) + "\n",
        encoding="utf-8"
    )

    temporal.replace(CACHE)


def traducir_online(texto):
    global CONSULTAS, FALLOS

    if CONSULTAS >= MAX_CONSULTAS:
        return None

    if FALLOS >= MAX_FALLOS:
        return None

    CONSULTAS += 1

    try:
        parametros = urlencode({
            "client": "gtx",
            "sl": "auto",
            "tl": "es",
            "dt": "t",
            "q": texto
        })

        url = (
            "https://translate.googleapis.com/"
            "translate_a/single?"
            + parametros
        )

        solicitud = Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0"
            }
        )

        with urlopen(
            solicitud,
            timeout=8
        ) as respuesta:
            datos = json.loads(
                respuesta.read().decode("utf-8")
            )

        traduccion = "".join(
            parte[0]
            for parte in datos[0]
            if parte and parte[0]
        ).strip()

        if traduccion_valida(traduccion):
            time.sleep(0.5)
            return traduccion

    except Exception:
        FALLOS += 1
        print("Traductor externo no disponible.")

    return None


def traducir_categoria(categoria):
    global NUEVAS

    resultado = []

    for parte in categoria.split(";"):
        nombre = parte.strip()
        clave = nombre.casefold()

        if clave in TRADUCCIONES:
            resultado.append(TRADUCCIONES[clave])
            continue

        if clave in ESPANOL:
            resultado.append(ESPANOL[clave])
            continue

        if clave in MEMORIA:
            resultado.append(MEMORIA[clave])
            continue

        if clave in INTENTADAS:
            resultado.append(nombre)
            continue

        INTENTADAS.add(clave)

        traduccion = traducir_online(nombre)

        if traduccion:
            MEMORIA[clave] = traduccion
            resultado.append(traduccion)
            NUEVAS += 1

            print(
                f"Nueva categoría: "
                f"{nombre} -> {traduccion}"
            )

        else:
            resultado.append(nombre)
            PENDIENTES.add(nombre)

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

    cargar_cache()

    with ARCHIVO.open(
        "r", encoding="utf-8", newline=""
    ) as archivo:
        contenido = archivo.read()

    resultado = "".join(
        traducir_linea(linea)
        for linea in contenido.splitlines(
            keepends=True
        )
    )

    if resultado != contenido:
        temporal = ARCHIVO.with_suffix(".tmp")

        with temporal.open(
            "w", encoding="utf-8", newline=""
        ) as archivo:
            archivo.write(resultado)

        temporal.replace(ARCHIVO)

    guardar_cache()

    print("=" * 45)
    print("ACTITUD VLOGS IPTV AUTOLIST")
    print("TRADUCCIÓN HÍBRIDA AUTOMÁTICA")
    print("=" * 45)

    print(f"Canales traducidos: {TOTAL}")
    print(f"Nuevas traducciones: {NUEVAS}")
    print(f"Traducciones guardadas: {len(MEMORIA)}")
    print(f"Consultas externas: {CONSULTAS}")

    if PENDIENTES:
        print("\nCategorías pendientes:")

        for categoria in sorted(PENDIENTES):
            print(f" - {categoria}")

    print("\nProceso finalizado correctamente.")


if __name__ == "__main__":
    main()
