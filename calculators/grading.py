"""Escala única de letras da nota RV e versão da fórmula que a gerou."""

# Aumente ao mudar pesos, tetos ou faixas de roll: notas de versões diferentes não são comparáveis.
# 1 = até dez/2026 (passos do ZZZ estimados, CRIT sempre no peso máximo, teto com subs que o guia não pede)
RV_FORMULA_VERSION = 2

GRADE_FLOORS = ((90.0, "SSS"), (75.0, "SS"), (60.0, "S"), (45.0, "A"), (30.0, "B"), (15.0, "C"))


def score_to_grade(score: float) -> str:
    """Letra da nota RV (0 a 100). Toda tela que mostra nota de peça ou de build passa por aqui."""
    return next((grade for floor, grade in GRADE_FLOORS if score >= floor), "D")


def formula_version_of(snapshot_details: dict) -> int:
    """Versão da fórmula de um snapshot; os antigos não têm marca e valem 1."""
    try:
        return int((snapshot_details or {}).get("rv_formula_version") or 1)
    except (TypeError, ValueError):
        return 1
