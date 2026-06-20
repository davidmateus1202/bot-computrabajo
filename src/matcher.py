"""Puntua que tan bien encaja una oferta con el perfil del candidato usando Claude."""
import json

from anthropic import Anthropic

from . import config
from .models import Oferta

_cliente: Anthropic | None = None


def _get_cliente() -> Anthropic:
    global _cliente
    if _cliente is None:
        _cliente = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _cliente


_PROMPT_SISTEMA = """Eres un asistente experto en seleccion de talento de TI.
El candidato es DESARROLLADOR DE SOFTWARE: programacion de paginas web,
aplicaciones moviles y backend (Flutter, Laravel/PHP, Vue.js, JavaScript,
Python, APIs REST, bases de datos).

Evalua que tan bien encaja una oferta de empleo con su perfil.
Devuelve SIEMPRE un objeto JSON valido con exactamente estas claves:
{"score": <entero 0-100>, "razon": "<explicacion breve en espaniol, max 2 frases>"}

Reglas de puntuacion:
- Asigna score 0 a ofertas que NO sean de desarrollo/programacion de software,
  AUNQUE el titulo diga "desarrollador" (ej.: desarrollador gastronomico,
  comercial, de negocio o inmobiliario). El termino "desarrollador" en espaniol
  es ambiguo; solo cuenta el desarrollo de software.
- Solo puntua alto (70-100) vacantes reales de ingenieria/programacion de
  software con stack afin al candidato.
- Penaliza tecnologias o seniority muy lejanos al perfil.
- 100 = encaje perfecto de stack y seniority; 0 = nada que ver con software."""


def puntuar(oferta: Oferta, perfil: dict) -> tuple[int, str]:
    """Devuelve (score 0-100, razon)."""
    contenido_perfil = {
        "resumen": perfil["resumen"],
        "skills": perfil["skills"],
        "ingles": perfil["candidato"]["ingles"],
    }
    mensaje_usuario = (
        f"PERFIL DEL CANDIDATO:\n{json.dumps(contenido_perfil, ensure_ascii=False)}\n\n"
        f"OFERTA:\n"
        f"Titulo: {oferta.titulo}\n"
        f"Empresa: {oferta.empresa}\n"
        f"Ciudad: {oferta.ciudad}\n"
        f"Modalidad: {oferta.modalidad}\n"
        f"Salario: {oferta.salario}\n"
        f"Descripcion: {oferta.descripcion[:2500]}\n"
    )

    resp = _get_cliente().messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=300,
        system=_PROMPT_SISTEMA,
        messages=[{"role": "user", "content": mensaje_usuario}],
    )
    texto = resp.content[0].text.strip()
    try:
        # Limpia posibles fences ```json ... ```
        if texto.startswith("```"):
            texto = texto.split("```")[1].lstrip("json").strip()
        datos = json.loads(texto)
        score = max(0, min(100, int(datos["score"])))
        return score, str(datos.get("razon", ""))
    except (json.JSONDecodeError, KeyError, ValueError):
        return 0, f"No se pudo interpretar la respuesta del modelo: {texto[:120]}"
