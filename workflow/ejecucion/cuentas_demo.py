#!/usr/bin/env python3
"""Carga cuentas y matrículas de un CSV. Por defecto valida y simula sin red."""

import argparse
import csv
import json
import os
import re
import secrets
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = Path(__file__).resolve().parents[2]
LISTA = Path(__file__).with_name("lista-cuentas-demo.csv")
SALIDA = Path("C:/Users/USER/pluma-orquesta/cuentas-demo.csv")
CURSO = "Nivelación en Lenguaje"
CORREO_UP = re.compile(r"[^\s@]+@(?:alum\.)?up\.edu\.pe")
CAMPOS = ("correo", "nombre", "seccion", "docente", "es_demo")


@dataclass(frozen=True)
class Cuenta:
    correo: str
    nombre: str
    seccion: str
    docente: str
    es_demo: bool


def leer_lista(ruta):
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = csv.DictReader(archivo)
        if not set(CAMPOS[:-1]).issubset(filas.fieldnames or []):
            raise ValueError("El CSV requiere correo, nombre, seccion y docente.")
        cuentas = []
        vistas = {}
        matriculas = set()
        for numero, fila in enumerate(filas, start=2):
            correo, nombre, seccion, docente, demo = [(fila.get(campo) or "").strip() for campo in CAMPOS]
            correo, docente, demo = correo.lower(), docente.lower(), demo.lower()
            if (not CORREO_UP.fullmatch(correo) or not nombre or bool(seccion) != bool(docente)
                    or (docente and not CORREO_UP.fullmatch(docente)) or demo not in {"", "0", "1", "false", "true"}):
                raise ValueError(f"Datos incompletos o inválidos en la fila {numero}.")
            cuenta = Cuenta(correo, nombre, seccion, docente, demo in {"1", "true"})
            identidad = (nombre, cuenta.es_demo, bool(seccion))
            clave = (correo, seccion, docente)
            if vistas.setdefault(correo, identidad) != identidad or clave in matriculas:
                raise ValueError(f"Cuenta incoherente o fila duplicada en la fila {numero}.")
            matriculas.add(clave)
            cuentas.append(cuenta)
    docentes = {cuenta.correo for cuenta in cuentas if not cuenta.seccion}
    if not cuentas or any(cuenta.docente not in docentes for cuenta in cuentas if cuenta.seccion):
        raise ValueError("Incluye una fila sin sección ni docente para cada docente de la lista.")
    return cuentas


def contrasenas_nuevas(cuentas):
    claves = {}
    usadas = set()
    for correo in dict.fromkeys(cuenta.correo for cuenta in cuentas):
        clave = secrets.token_urlsafe(24)
        while clave in usadas or not all(re.search(patron, clave) for patron in (r"[A-Z]", r"[a-z]", r"[0-9]", r"[-_]")):
            clave = secrets.token_urlsafe(24)
        claves[correo] = clave
        usadas.add(clave)
    return claves


def guardar_o_recuperar(ruta, cuentas, claves):
    ruta = ruta.resolve()
    if ruta.is_relative_to(REPO):
        raise ValueError("Guarda el archivo de contraseñas fuera del repositorio.")
    try:
        descriptor = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        with ruta.open(encoding="utf-8", newline="") as archivo:
            filas = list(csv.DictReader(archivo))
        recuperadas = {fila.get("correo"): fila.get("contrasena") for fila in filas}
        esperadas = [asdict(cuenta) for cuenta in cuentas]
        if ([{campo: fila.get(campo) for campo in CAMPOS} for fila in filas]
                != [{campo: str(fila[campo]) for campo in CAMPOS} for fila in esperadas]
                or any(fila.get("contrasena") != recuperadas.get(fila.get("correo")) for fila in filas)
                or any(not clave or len(clave) < 14 for clave in recuperadas.values())
                or len(set(recuperadas.values())) != len(claves)):
            raise ValueError("La salida existente no coincide con esta lista o tiene contraseñas inválidas.")
        return recuperadas

    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=[*CAMPOS, "contrasena"])
        escritor.writeheader()
        for cuenta in cuentas:
            escritor.writerow({**asdict(cuenta), "contrasena": claves[cuenta.correo]})
        archivo.flush()
        os.fsync(archivo.fileno())
    return claves


class SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Supabase:
    def __init__(self):
        archivo = REPO / "chat-ia" / ".env.local"
        valores = {}
        if archivo.is_file():
            for linea in archivo.read_text(encoding="utf-8-sig").splitlines():
                nombre, igual, valor = linea.partition("=")
                if igual and not nombre.lstrip().startswith("#"):
                    valores[nombre.strip()] = valor.strip().strip("\"'")
        config = {**valores, **os.environ}
        self.url = (config.get("SUPABASE_URL") or config.get("NEXT_PUBLIC_SUPABASE_URL") or "").rstrip("/")
        clave = config.get("SUPABASE_SECRET_KEY") or config.get("SUPABASE_SERVICE_ROLE_KEY")
        destino = urlsplit(self.url)
        if not clave or not destino.hostname or not (
            destino.scheme == "https" or (destino.scheme == "http" and destino.hostname in {"localhost", "127.0.0.1", "::1"})
        ):
            raise ValueError("Configura la URL de Supabase y su clave de servicio.")
        self.headers = {"apikey": clave, "Content-Type": "application/json"}
        if not clave.startswith("sb_"):
            self.headers["Authorization"] = f"Bearer {clave}"
        self.http = build_opener(SinRedireccion())

    def pedir(self, metodo, ruta, *, params=None, cuerpo=None, prefer=None):
        url = f"{self.url}{ruta}" + (f"?{urlencode(params)}" if params else "")
        headers = {**self.headers, "Prefer": prefer} if prefer else self.headers
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        try:
            with self.http.open(Request(url, data=datos, headers=headers, method=metodo), timeout=30) as respuesta:
                contenido = respuesta.read()
        except HTTPError as error:
            raise RuntimeError(f"Supabase devolvió HTTP {error.code} en {metodo} {ruta}.") from None
        except (URLError, TimeoutError):
            raise RuntimeError(f"No se pudo conectar a Supabase en {metodo} {ruta}.") from None
        return json.loads(contenido) if contenido else None

    def preparar(self, cuentas, curso):
        cursos = self.pedir("GET", "/rest/v1/cursos", params={"select": "id", "nombre": f"eq.{curso}"})
        if len(cursos) != 1:
            raise ValueError("Indica con --curso un nombre que identifique un único curso.")
        self.pedir("GET", "/rest/v1/secciones", params={"select": "id", "limit": 0})
        filas = self.pedir("POST", "/rest/v1/rpc/usuarios_para_listas", cuerpo={
            "p_correos": list(dict.fromkeys(cuenta.correo for cuenta in cuentas)),
        })
        existentes = {fila["correo"]: fila["user_id"] for fila in filas}
        if len(existentes) != len(filas):
            raise ValueError("Auth contiene más de una cuenta con el mismo correo de la lista.")
        alumnos = {existentes[c.correo] for c in cuentas if c.seccion and c.correo in existentes}
        if alumnos:
            perfiles = self.pedir("GET", "/rest/v1/perfiles", params={
                "select": "user_id", "rol": "eq.docente", "user_id": f"in.({','.join(sorted(alumnos))})",
            })
            if perfiles:
                raise ValueError("Una cuenta docente existente figura como alumno en el CSV.")
        return cursos[0]["id"], existentes

    def cuenta(self, cuenta, clave, usuario_id):
        datos = {"email": cuenta.correo, "password": clave, "user_metadata": {"nombre": cuenta.nombre}}
        if cuenta.es_demo:
            datos["email_confirm"] = True
        if usuario_id:
            self.pedir("PUT", f"/auth/v1/admin/users/{usuario_id}", cuerpo=datos)
        else:
            usuario_id = self.pedir("POST", "/auth/v1/admin/users", cuerpo=datos)["id"]
        self.pedir("POST", "/rest/v1/perfiles", params={"on_conflict": "user_id"},
                   cuerpo={"user_id": usuario_id}, prefer="resolution=ignore-duplicates")
        self.pedir("PATCH", "/rest/v1/perfiles", params={"user_id": f"eq.{usuario_id}"}, cuerpo={
            "rol": "alumno" if cuenta.seccion else "docente", "es_demo": cuenta.es_demo,
        })
        return usuario_id

    def seccion(self, curso_id, nombre, docente_id):
        filas = self.pedir("POST", "/rest/v1/secciones", cuerpo={
            "curso_id": curso_id, "nombre": nombre, "docente_id": docente_id,
        }, params={"on_conflict": "curso_id,nombre,docente_id", "select": "id"},
            prefer="resolution=merge-duplicates,return=representation")
        return filas[0]["id"]

    def matricular(self, filas):
        self.pedir("POST", "/rest/v1/matriculas", cuerpo=filas,
                   params={"on_conflict": "seccion_id,correo"}, prefer="resolution=merge-duplicates")


def aplicar(supabase, cuentas, claves, curso_id, existentes):
    ids = {}
    for cuenta in cuentas:
        if cuenta.correo not in ids:
            ids[cuenta.correo] = supabase.cuenta(cuenta, claves[cuenta.correo], existentes.get(cuenta.correo))
    secciones = {}
    filas = []
    for cuenta in cuentas:
        if cuenta.seccion:
            clave = (cuenta.seccion, cuenta.docente)
            if clave not in secciones:
                secciones[clave] = supabase.seccion(curso_id, cuenta.seccion, ids[cuenta.docente])
            filas.append({"seccion_id": secciones[clave], "correo": cuenta.correo})
    if filas:
        supabase.matricular(filas)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lista", type=Path, nargs="?", default=LISTA)
    modos = parser.add_mutually_exclusive_group()
    modos.add_argument("--simular", action="store_true", help="valida y genera claves en memoria (predeterminado)")
    modos.add_argument("--aplicar", action="store_true", help="crea o actualiza las cuentas y sus matrículas")
    parser.add_argument("--curso", default=CURSO)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args(argv)
    try:
        cuentas = leer_lista(args.lista)
        claves = contrasenas_nuevas(cuentas)
        if args.aplicar:
            supabase = Supabase()
            curso_id, existentes = supabase.preparar(cuentas, args.curso)
            claves = guardar_o_recuperar(args.salida, cuentas, claves)
            aplicar(supabase, cuentas, claves, curso_id, existentes)
    except (ValueError, RuntimeError, OSError, csv.Error) as error:
        parser.exit(1, f"{error}\n")
    secciones = {(c.seccion, c.docente) for c in cuentas if c.seccion}
    modo = "Aplicado" if args.aplicar else "Simulación"
    print(f"{modo}: {len(claves)} cuentas, {len(secciones)} secciones, {sum(bool(c.seccion) for c in cuentas)} matrículas.")


if __name__ == "__main__":
    main()
