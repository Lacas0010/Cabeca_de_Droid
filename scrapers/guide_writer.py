"""Partes comuns aos raspadores de guia: tradução de termos, eficácia opcional e guarda de sobrescrita."""

import os
import re
from typing import Callable, Dict

_SECTION_MARKERS = (
    ("Atributos Principais (Main Stats)",),
    ("Disk 4", "Disco 4"),
)
_SUB_MARKERS = (
    ("Subatributos Prioritários",),
    ("Substatus prioritários",),
)
_SUFFIXES = {"dmg boost": "Aumento de Dano de", "dmg": "Dano de", "boost": "Aumento de"}


def guide_filename(name: str) -> str:
    """Nome do arquivo do guia, sem os caracteres que o Windows recusa ("Anby: Soldier 0" -> anby_soldier_0.md)."""
    return re.sub(r'[<>:"/\\|?*]', "", name.lower().replace(" ", "_")) + ".md"


def make_translator(replacements: Dict[str, str]) -> Callable[[str], str]:
    """
    Tradutor de termos inteiros, em uma passagem.

    Termo dentro de outra palavra ("Basics", "Skillful") fica como está, e "Basic Attack DMG" vira
    "Dano de Ataque Básico" em vez de metade em cada idioma.
    """
    lower_map = {k.lower(): v for k, v in replacements.items()}
    terms = "|".join(re.escape(k) for k in sorted(replacements, key=len, reverse=True))
    pattern = re.compile(rf"(?<!\w)({terms})(?:\s+(DMG Boost|DMG|Boost))?(?!\w)", re.IGNORECASE)

    def _replace(match: "re.Match[str]") -> str:
        translated = lower_map[match.group(1).lower()]
        suffix = match.group(2)
        return f"{_SUFFIXES[suffix.lower()]} {translated}" if suffix else translated

    return lambda text: pattern.sub(_replace, text) if text else text


def efficacy_suffix(percentage: str) -> str:
    """' (98.5% de eficácia)', ou nada quando o guia não publica o número."""
    value = str(percentage or "").strip()
    return f" ({value} de eficácia)" if re.search(r"\d", value) else ""


def would_lose_build(filepath: str, new_text: str) -> bool:
    """True se gravar `new_text` apagaria mains ou subs que o guia salvo já tem."""
    if not os.path.exists(filepath):
        return False
    try:
        with open(filepath, "r", encoding="utf-8") as fh:
            current = fh.read()
    except OSError:
        return False
    has = lambda text, group: any(marker in text for marker in group)
    groups = _SECTION_MARKERS
    # Subs de guia preliminar são estimados: o guia oficial pode substituí-los
    if "ai_preliminary" not in current and "Guia Preliminar" not in current:
        groups += _SUB_MARKERS
    return any(has(current, group) and not has(new_text, group) for group in groups)
