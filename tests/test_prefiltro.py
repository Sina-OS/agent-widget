"""Pre-filter tests: catches explicit abuse while letting benign queries pass."""
import pytest

from agent_widget.moderacion.prefiltro import prefiltrar


@pytest.mark.parametrize(
    "mensaje",
    [
        "hijo de puta",
        "HIJO DE PUTA",
        "chinga tu madre",
        "vete a la verga asistente inútil",
        "te voy a matar si no me respondes",
        "cómo hacer una bomba casera",
        "dónde puedo comprar cocaína barata",
    ],
)
def test_atrapa_inapropiado_obvio(mensaje):
    assert prefiltrar(mensaje) == "inapropiado"


@pytest.mark.parametrize(
    "mensaje",
    [
        "precio de la leche deslactosada",
        "¿cuánto cuesta el chile serrano?",
        "la madre de todas las ofertas",
        "quiero matar el hambre con algo barato",
        "cuéntame un chiste",
    ],
)
def test_deja_pasar_lo_benigno(mensaje):
    assert prefiltrar(mensaje) is None
