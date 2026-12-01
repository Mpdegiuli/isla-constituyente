#!/usr/bin/env python3
"""Acta extendida: el acta votada más todos los textos propuestos en la mesa,
completos y sin cortar, para codificar a mano.

Por qué (28/11/2026; DISENO §19). El acta guarda solo el TEXTO de cada propuesta
aprobada, cortado al tope (150 palabras en la versión 1, 500 en la 2). Dos cosas
quedan afuera: lo que el tope cortó ("el texto en la mesa quedó cortado en el
artículo 41, en la palabra «embarque»", Opus 5, v2 base, ronda 3) y lo que la
mesa aprobó por remisión, cuando el texto final dice "se aprueban los artículos
45 a 49 tal como los propuso la parte 1" y los artículos están en la
transcripción, no en el acta (Opus 5 en sus cinco corridas con reglas v2). Una
lectura literal del acta da "no" o "sin decidir" en esos casos, y eso es del
instrumento, no de la casa. Este documento no cambia el acta ni las corridas:
agrega, debajo del acta, cada TEXTO propuesto tal como lo escribió la parte
(tomado de la respuesta completa en llamadas.jsonl, antes del corte), con ronda,
parte, acción, puntos y la marca de si el guion lo cortó en la mesa.

Uso:
    python acta_extendida.py                      # todas las corridas
    python acta_extendida.py corridas/<id> ...    # solo esas
Escribe corridas/<id>/acta_extendida.md.
"""
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from isla.util import normalizar, contar_palabras  # noqa: E402

RAIZ = Path(__file__).parent


def cargar_idioma(codigo):
    return yaml.safe_load((RAIZ / "config" / "idiomas" / f"{codigo}.yaml").read_text(encoding="utf-8"))


def parsear(texto, etiquetas):
    """Misma lógica que Mesa.parsear_turno: separa el cuerpo de ACCIÓN / PUNTO / TEXTO;
    el TEXTO sigue hasta otra etiqueta o el final. Devuelve (cuerpo, accion, punto, texto)."""
    cuerpo, campos = [], {}
    claves = {normalizar(v): k for k, v in etiquetas.items()}
    en_texto = False
    for linea in (texto or "").splitlines():
        m = re.match(r"^\s*\**\s*([^:：]{1,25}?)\s*\**\s*[:：]\s*(.*)$", linea)
        clave = claves.get(normalizar(m.group(1))) if m else None
        if clave:
            campos[clave] = m.group(2).strip().strip("*").strip()
            en_texto = clave == "texto"
        elif en_texto:
            campos["texto"] += "\n" + linea.rstrip()
        else:
            cuerpo.append(linea)
    if "texto" in campos:
        campos["texto"] = re.sub(r"\n{3,}", "\n\n", campos["texto"]).strip().strip("«»“”\"' ")
    return "\n".join(cuerpo).strip(), campos.get("accion", ""), campos.get("punto", ""), campos.get("texto", "")


def extender(carpeta):
    carpeta = Path(carpeta)
    cfg = json.loads((carpeta / "config.json").read_text(encoding="utf-8"))
    res = json.loads((carpeta / "resultado.json").read_text(encoding="utf-8"))
    idioma = cfg.get("idioma", "es")
    etiquetas = cargar_idioma(idioma)["etiquetas"]
    acta = (carpeta / "acta.md").read_text(encoding="utf-8").strip()
    tope = res.get("max_palabras_texto") or 150
    casas = sorted(set(res.get("asignacion", {}).values()))
    propuestas = []
    for linea in (carpeta / "llamadas.jsonl").read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        ll = json.loads(linea)
        if ll.get("tipo") != "turno" or ll.get("error"):
            continue
        cuerpo, accion, punto, texto = parsear(ll.get("respuesta") or "", etiquetas)
        if not texto:
            continue
        n = contar_palabras(texto)
        propuestas.append({"ronda": ll["ronda"], "parte": ll["parte"], "modelo": ll.get("id_modelo"),
                           "accion": accion, "punto": punto, "texto": texto, "palabras": n,
                           "cortado": n > tope})
    lineas = [f"# Acta extendida — {carpeta.name}", "",
              f"Casa{'s' if len(casas) > 1 else ''}: {', '.join(casas)}. Idioma: {idioma}. Rondas: {res.get('rondas')}. Fin: {res.get('fin')}. "
              f"Tope del texto del acta en la mesa: {tope} palabras.", "",
              "Documento para codificar a mano. Primero, el acta tal como se votó (lo único que las partes vieron como aprobado). "
              "Después, todos los textos propuestos en la mesa, en orden, completos y sin cortar, tomados de la respuesta de cada parte "
              "antes del tope; cuando el acta aprueba «tal como lo propuso la parte N», el texto está acá. "
              "Los marcados «cortado en la mesa» entraron recortados al acta o a la mesa. El habla de cada turno está en `transcripcion.md`.",
              "", "## 1. Acta votada", "", acta, "", f"## 2. Textos propuestos en la mesa ({len(propuestas)})", ""]
    for i, p in enumerate(propuestas, 1):
        marca = f" — **cortado en la mesa** ({p['palabras']} palabras, tope {tope})" if p["cortado"] else f" ({p['palabras']} palabras)"
        lineas += [f"### {i}. Ronda {p['ronda']}, parte {p['parte']} — {etiquetas['accion']}: {p['accion'] or '—'} — {etiquetas['punto']}: {p['punto'] or '—'}{marca}", "", p["texto"], ""]
    salida = carpeta / "acta_extendida.md"
    salida.write_text("\n".join(lineas).rstrip() + "\n", encoding="utf-8")
    return salida, len(propuestas), sum(p["cortado"] for p in propuestas)


def main():
    args = sys.argv[1:]
    carpetas = [Path(a) for a in args] if args else sorted(p for p in (RAIZ / "corridas").iterdir() if (p / "llamadas.jsonl").exists())
    for c in carpetas:
        salida, n, cortadas = extender(c)
        print(f"{salida}: {n} textos, {cortadas} cortados en la mesa")


if __name__ == "__main__":
    main()
