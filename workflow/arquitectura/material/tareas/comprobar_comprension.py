#!/usr/bin/env python3
"""Paso 1: entender qué pide el alumno (TASK-54 → TASK-60).

Sin argumentos (sin red, lo corre la CI):
  - el módulo comprension.py (ficha válida, memoria de la sesión, hilos);
  - con la ficha correcta, EDÜKA hace lo esperado en los 33 casos de extraido/comprension/casos.json;
  - el flujo: la ficha se pide con sesión, se guarda, y si el modelo falla deciden las reglas.
--reglas            línea base: qué hace EDÜKA con las reglas solas (sin ficha).
--modelo [N]        llama al modelo en los N primeros casos «corto» (máximo 15) y compara la ficha.
"""

import argparse
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

MAT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAT))
import config as _config_flujo  # noqa: E402
_config_flujo.FLUJO = "main"  # Prueba el camino de main; el flujo nuevo está en comprobar_flujo_nuevo.py.

import comprension  # noqa: E402
import pedagogia as P  # noqa: E402
import responder_pluma as RP  # noqa: E402
import revision as R  # noqa: E402

CASOS = json.loads((MAT / "extraido" / "comprension" / "casos.json").read_text(encoding="utf-8"))["casos"]
GRUPOS = {"rae": "RAE: palabra y política", "revision": "Revisar el texto", "ayuda": "Ayuda o intento",
          "hilo": "Seguir el tema o cambiar", "social": "Saludo", "temas": "Temas vistos"}


def mensajes(caso: dict) -> list[dict]:
    previos = [{"role": m["role"], "content": m["content"]} for m in caso["previos"]]
    return previos + [{"role": "user", "content": caso["mensaje"]}]


def con_fichas(caso: dict, ultima: dict | None) -> None:
    """Fichas como las dejaría el paso 1: las de los mensajes previos y la del último (si hay)."""
    comprension.abrir({})
    for m in caso["previos"]:
        if m.get("ficha"):
            comprension.anotar(m["content"], m["ficha"])
    if ultima is not None:
        comprension.anotar(caso["mensaje"], ultima)


def efecto(caso: dict) -> dict[str, tuple[bool, object]]:
    """Lo que hace EDÜKA con las fichas cargadas (o con las reglas, si no hay)."""
    msgs = mensajes(caso)
    usuarios = RP.mensajes_usuario(msgs)
    ultimo = caso["mensaje"]
    salida = {}
    for clave, esperado in caso["efecto"].items():
        if clave == "palabra_rae":
            obtenido = RP.palabra_para_rae(msgs) or "(ninguna)"
            salida[clave] = (obtenido == esperado, obtenido)
        elif clave == "politica":
            obtenido = P.decidir_conducta(msgs, True)
            salida[clave] = (obtenido == esperado, obtenido)
        elif clave == "politica_no":
            obtenido = P.decidir_conducta(msgs, True)
            salida[clave] = (obtenido != esperado, obtenido)
        elif clave == "revisa":
            obtenido = R.texto_en_revision(usuarios) is not None
            salida[clave] = (obtenido == esperado, obtenido)
        else:
            func = {"ayuda": P.es_pedido_ayuda, "sigue": RP.es_seguimiento, "social": P.es_social,
                    "contexto": P.es_contexto}[clave]
            obtenido = func(ultimo)
            salida[clave] = (obtenido == esperado, obtenido)
    return salida


def bien(resultado: dict) -> bool:
    return all(ok for ok, _ in resultado.values())


def grupo(caso: dict) -> str:
    return GRUPOS[caso["id"].split("-")[0]]


# ---------- Sin red ----------

class Modulo(unittest.TestCase):
    def tearDown(self):
        comprension.cerrar()

    def test_ficha_valida(self):
        self.assertEqual(comprension.leer('{"quiere": "rae", "sigue_tema": false, "palabra": "Reservar."}'),
                         {"quiere": "rae", "sigue_tema": False, "palabra": "reservar"})
        self.assertEqual(comprension.leer('```json\n{"quiere": "ayuda", "sigue_tema": true, "palabra": "x"}\n```'),
                         {"quiere": "ayuda", "sigue_tema": True, "palabra": None})
        for malo in ['{"quiere": "quiz", "sigue_tema": false}', '{"quiere": "rae", "sigue_tema": "si"}', "no es json", "[]"]:
            self.assertIsNone(comprension.leer(malo), malo)
        self.assertIsNone(comprension.leer('{"quiere": "rae", "sigue_tema": false, "palabra": "dos palabras"}')["palabra"])

    def test_sin_memoria_no_hay_ficha(self):
        comprension.cerrar()
        self.assertIsNone(comprension.quiere("hola"))
        comprension.anotar("hola", {"quiere": "social", "sigue_tema": False})
        self.assertIsNone(comprension.quiere("hola"))

    def test_memoria_de_la_sesion(self):
        comprension.abrir({"basura": {"quiere": "nada"}})
        self.assertEqual(comprension.guardadas(), {})
        comprension.anotar("  No  capto ", {"quiere": "ayuda", "sigue_tema": True, "palabra": None})
        self.assertEqual(comprension.quiere("no capto"), "ayuda")
        guardadas = comprension.guardadas()
        self.assertNotIn("capto", json.dumps(guardadas))  # sin el texto del alumno
        comprension.abrir(guardadas)
        self.assertTrue(comprension.sigue_tema("no capto"))
        for i in range(comprension.MAX_GUARDADAS + 5):
            comprension.anotar(f"mensaje {i}", {"quiere": "otro", "sigue_tema": False})
        self.assertEqual(len(comprension.guardadas()), comprension.MAX_GUARDADAS)

    def test_con_memoria_lleva_las_fichas_a_otro_hilo(self):
        from concurrent.futures import ThreadPoolExecutor
        comprension.abrir({})
        comprension.anotar("revisa esto", {"quiere": "revision", "sigue_tema": False})
        with ThreadPoolExecutor(1) as hilo:
            sin = hilo.submit(comprension.quiere, "revisa esto").result()
            con = hilo.submit(comprension.con_memoria(comprension.quiere), "revisa esto").result()
        self.assertIsNone(sin)
        self.assertEqual(con, "revision")

    def test_mensaje_al_modelo(self):
        caso = next(c for c in CASOS if c["id"] == "rae-7")
        texto = comprension.mensaje_modelo(mensajes(caso))
        self.assertIn("Estudiante: <entrada_estudiante>\nsegun la rae que significa reservar\n</entrada_estudiante>", texto)
        self.assertIn("<<<MENSAJE>>>\n<entrada_estudiante>\npuedes consultar a la rae?\n</entrada_estudiante>", texto)
        self.assertIn("EDÜKA: Ese tema", texto)  # los turnos del tutor no se marcan
        self.assertIn("(no hay)", comprension.mensaje_modelo([{"role": "user", "content": "hola"}]))


class ConFichaCorrecta(unittest.TestCase):
    """Si el paso 1 entiende bien, EDÜKA hace lo esperado en todos los casos."""

    def test_todos_los_casos(self):
        for caso in CASOS:
            with self.subTest(caso["id"]):
                con_fichas(caso, caso["ficha"])
                resultado = efecto(caso)
                comprension.cerrar()
                self.assertTrue(bien(resultado), f"{caso['id']}: {resultado}")


class PuntuacionInventada(unittest.TestCase):
    """Del PR #34: una «corrección» de puntuación solo mueve signos y no inventa signos dobles."""

    TEXTO = "La tecnologia tiene muchos beneficios. Sin embargo hay que usarla con cuidado."

    def revisa(self, fragmento, correccion):
        return R.verificar(self.TEXTO, [{"tipo": "puntuacion", "fragmento": fragmento, "correccion": correccion, "regla": "r"}])

    def test_descarta_signos_inventados_y_cambios_de_redaccion(self):
        self.assertEqual(self.revisa("muchos beneficios.", "muchos beneficios.."), [])
        self.assertEqual(self.revisa("Sin embargo hay", "No obstante, hay"), [])

    def test_conserva_la_coma_que_falta(self):
        self.assertEqual(len(self.revisa("Sin embargo hay", "Sin embargo, hay")), 1)


class Flujo(unittest.TestCase):
    HILO = [{"role": "user", "content": "segun la rae que significa reservar"}]

    def correr(self, data, generar_ficha):
        crudo = "No tengo soporte. [SIN_SOPORTE]"
        with (
            patch.object(RP, "generar_ficha", side_effect=generar_ficha) as ficha,
            patch.object(RP, "consulta_rae", return_value="") as rae,
            patch.object(RP, "recuperar", return_value=[]),
            patch.object(RP, "_leer_cache", return_value=None),
            patch.object(RP, "_guardar_cache"),
            patch.object(RP, "_indice", {"version_indice": "sha256:de-prueba"}),
            patch.object(RP, "hablar", return_value=crudo),
            patch.object(RP, "hablar_flujo", return_value=iter([{"crudo": crudo, "enviado": "", "motivo": "STOP"}])),
        ):
            fin = list(RP.fluir(data))[-1]
        return fin, ficha, rae

    def test_con_sesion_pide_la_ficha_y_la_guarda(self):
        respuesta = '{"quiere": "rae", "sigue_tema": false, "palabra": "reservar"}'
        fin, ficha, rae = self.correr({"messages": self.HILO, "prueba": None}, lambda *a: respuesta)
        self.assertEqual(ficha.call_count, 1)
        rae.assert_called_once_with("reservar")  # antes: «que»
        self.assertEqual(list(fin["prueba"]["fichas"].values()), [json.loads(respuesta)])
        # El turno siguiente reutiliza la ficha guardada: no vuelve a llamar al modelo.
        _, otra, _ = self.correr({"messages": self.HILO, "prueba": fin["prueba"]}, lambda *a: respuesta)
        self.assertEqual(otra.call_count, 0)

    def test_si_el_modelo_falla_deciden_las_reglas(self):
        def falla(*a):
            raise RuntimeError("sin red")
        fin, _, rae = self.correr({"messages": self.HILO, "prueba": None}, falla)
        self.assertEqual(fin["tipo"], "fin")
        rae.assert_called_once_with("que")  # la regla de siempre

    def test_sin_sesion_o_apagado_no_llama_al_modelo(self):
        _, ficha, _ = self.correr({"messages": self.HILO}, lambda *a: "{}")
        self.assertEqual(ficha.call_count, 0)
        with patch.dict("os.environ", {"PLUMA_COMPRENSION": "0"}):
            _, ficha, _ = self.correr({"messages": self.HILO, "prueba": None}, lambda *a: "{}")
        self.assertEqual(ficha.call_count, 0)


# ---------- Mediciones ----------

def tabla(filas: list[tuple[dict, dict]], titulo: str) -> int:
    print(f"\n## {titulo}")
    por_grupo: dict[str, list[bool]] = {}
    for caso, resultado in filas:
        por_grupo.setdefault(grupo(caso), []).append(bien(resultado))
    for nombre, oks in por_grupo.items():
        print(f"  {nombre}: {sum(oks)}/{len(oks)}")
    total = sum(bien(r) for _, r in filas)
    print(f"  TOTAL: {total}/{len(filas)}")
    for caso, resultado in filas:
        if not bien(resultado):
            malos = {k: v[1] for k, v in resultado.items() if not v[0]}
            print(f"    ✗ {caso['id']} «{caso['mensaje'][:50]}» → {malos}")
    return total


def medir_reglas(casos: list[dict]) -> list[tuple[dict, dict]]:
    filas = []
    for caso in casos:
        comprension.abrir({})  # sin fichas: deciden las reglas
        filas.append((caso, efecto(caso)))
        comprension.cerrar()
    return filas


def medir_modelo(casos: list[dict]) -> None:
    filas_ficha, filas_efecto = [], []
    for caso in casos:
        try:
            obtenida = comprension.pedir(mensajes(caso), RP.generar_ficha)
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            obtenida = None
            print(f"  {caso['id']}: falló la llamada ({type(exc).__name__})")
        esperada = caso["ficha"]
        campos = {k: (obtenida is not None and obtenida[k] == esperada[k], (obtenida or {}).get(k))
                  for k in ("quiere", "sigue_tema", "palabra")}
        filas_ficha.append((caso, campos))
        con_fichas(caso, obtenida)
        filas_efecto.append((caso, efecto(caso)))
        comprension.cerrar()
    tabla(filas_ficha, "Modelo: ficha igual a la esperada")
    tabla(filas_efecto, "Modelo: EDÜKA hace lo esperado con esa ficha")
    tabla(medir_reglas(casos), "Reglas de hoy en los mismos casos")


def final_documento() -> None:
    """TASK-60: conversaciones del documento de la docente por fluir(), con el paso 1 real (3 llamadas).
    La búsqueda, la RAE, la revisión y la respuesta son dobles: aquí se mira qué decide EDÜKA."""
    parrafo = next(c for c in CASOS if c["id"] == "revision-2")["mensaje"]
    conversaciones = [
        ("RAE, turno 1", [{"role": "user", "content": "segun la rae que significa reservar"}], None),
        ("RAE, turno 2", [{"role": "user", "content": "segun la rae que significa reservar"},
                          {"role": "assistant", "content": "Ese tema no está en el material del curso."},
                          {"role": "user", "content": "puedes consultar a la rae?"}], "turno1"),
        ("Párrafo", [{"role": "user", "content": parrafo}], None),
    ]
    sesion = None
    for nombre, hilo, usa in conversaciones:
        with (
            patch.object(RP, "consulta_rae", return_value="") as rae,
            patch.object(RP, "recuperar", return_value=[]),
            patch.object(RP, "_leer_cache", return_value=None),
            patch.object(RP, "_guardar_cache"),
            patch.object(RP, "_indice", {"version_indice": "sha256:de-prueba"}),
            patch.object(RP, "generar_revision", return_value='{"errores": []}') as revision,
            patch.object(RP, "hablar", return_value="Respuesta."),
            patch.object(RP, "hablar_flujo", return_value=iter([{"crudo": "Respuesta.", "enviado": "", "motivo": "STOP"}])),
        ):
            fin = list(RP.fluir({"messages": hilo, "prueba": sesion if usa else None}))[-1]
        if nombre == "RAE, turno 1":
            sesion = fin.get("prueba")
        palabra = rae.call_args.args[0] if rae.call_args else None
        print(f"  {nombre}: política={fin.get('politica')} · palabra a la RAE={palabra!r} · revisa el texto={revision.called}")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--reglas", action="store_true")
    args.add_argument("--modelo", nargs="?", type=int, const=15)
    args.add_argument("--final", action="store_true")
    opciones = args.parse_args()
    if opciones.final:
        final_documento()
    elif opciones.reglas:
        tabla(medir_reglas(CASOS), "Reglas de hoy (sin ficha)")
    elif opciones.modelo:
        medir_modelo([c for c in CASOS if c["corto"]][: min(opciones.modelo, 15)])
    else:
        unittest.main(argv=[sys.argv[0]])
