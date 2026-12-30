import hashlib
import json
import os
from urllib.parse import quote
from PIL import Image

CARPETA_ORIGEN = "logos"
CARPETA_DESTINO = "logos_estandar"
ARCHIVO_URLS = "urls_estandarizadas.txt"
ARCHIVO_CACHE = ".cache_logos.json"

USUARIO_REPO = os.getenv("GITHUB_REPOSITORY", "TU_USUARIO/TU_REPO")
URL_BASE_GITHUB = f"https://raw.githubusercontent.com/{USUARIO_REPO}/main/{CARPETA_DESTINO}/"
TAMANO_ESTANDAR = (400, 225)
EXTENSIONES = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


def hash_archivo(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def cargar_cache():
    if os.path.exists(ARCHIVO_CACHE):
        try:
            with open(ARCHIVO_CACHE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def guardar_cache(cache):
    with open(ARCHIVO_CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, sort_keys=True, ensure_ascii=False)


def estandarizar_logos():
    if not os.path.exists(CARPETA_ORIGEN):
        print(f"⚠ No existe '{CARPETA_ORIGEN}'.")
        return

    os.makedirs(CARPETA_DESTINO, exist_ok=True)
    cache = cargar_cache()
    nuevo_cache = {}
    entradas_urls = []

    archivos = sorted(
        a for a in os.listdir(CARPETA_ORIGEN)
        if os.path.isfile(os.path.join(CARPETA_ORIGEN, a)) and a.lower().endswith(EXTENSIONES)
    )

    procesados = 0
    omitidos = 0

    for archivo in archivos:
        ruta_origen = os.path.join(CARPETA_ORIGEN, archivo)
        digest = hash_archivo(ruta_origen)
        nombre_base = os.path.splitext(archivo)[0]
        nuevo_nombre = f"{nombre_base}.png"
        ruta_destino = os.path.join(CARPETA_DESTINO, nuevo_nombre)

        previo = cache.get(archivo)
        sin_cambios = (
            previo is not None
            and previo.get("hash") == digest
            and previo.get("salida") == nuevo_nombre
            and os.path.exists(ruta_destino)
        )

        if sin_cambios:
            omitidos += 1
        else:
            try:
                with Image.open(ruta_origen) as img:
                    img = img.convert("RGBA")
                    bbox = img.getbbox()
                    if bbox:
                        img = img.crop(bbox)

                    img.thumbnail(TAMANO_ESTANDAR, Image.Resampling.LANCZOS)
                    lienzo = Image.new("RGBA", TAMANO_ESTANDAR, (0, 0, 0, 0))
                    pos_x = (TAMANO_ESTANDAR[0] - img.width) // 2
                    pos_y = (TAMANO_ESTANDAR[1] - img.height) // 2
                    lienzo.paste(img, (pos_x, pos_y), img)

                    # compress_level moderado sin optimize=True para ganar velocidad
                    lienzo.save(ruta_destino, "PNG", compress_level=6)

                procesados += 1
            except Exception as e:
                print(f"❌ Error al procesar {archivo}: {e}")
                if previo and os.path.exists(os.path.join(CARPETA_DESTINO, previo.get("salida", ""))):
                    nuevo_cache[archivo] = previo
                    entradas_urls.append(f"{nombre_base} = {URL_BASE_GITHUB}{quote(previo['salida'])}")
                continue

        nuevo_cache[archivo] = {"hash": digest, "salida": nuevo_nombre}
        url_logo = f"{URL_BASE_GITHUB}{quote(nuevo_nombre)}"
        entradas_urls.append(f"{nombre_base} = {url_logo}")

    # Limpiar logos estándar huérfanos si borraste el original en logos/
    archivos_validos_salida = {v["salida"] for v in nuevo_cache.values()}
    for existente in os.listdir(CARPETA_DESTINO):
        ruta_existente = os.path.join(CARPETA_DESTINO, existente)
        if os.path.isfile(ruta_existente) and existente not in archivos_validos_salida:
            os.remove(ruta_existente)

    with open(ARCHIVO_URLS, "w", encoding="utf-8") as f_urls:
        f_urls.write("\n".join(entradas_urls) + ("\n" if entradas_urls else ""))

    guardar_cache(nuevo_cache)
    print(f"✔ Nuevos/actualizados: {procesados} | Omitidos (sin cambios): {omitidos}")


if __name__ == "__main__":
    print("=== INICIANDO ROBOT DE LOGOS (MODO INCREMENTAL) ===")
    estandarizar_logos()
    print("=== PROCESO FINALIZADO ===")
