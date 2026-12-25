import os
import re
import json
import logging
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from curl_cffi import requests
from core.paths import get_data_dir, get_resource_path
from core.atomic_io import atomic_write_json
from scrapers.manifest_validator import (
    assign_ids_by_name,
    is_official_id,
    normalize_element,
    validate_characters,
)


BASE_DIR = get_data_dir()
STATIC_DATA_DIR = os.path.join(BASE_DIR, "static_data")
_RE_NON_ALNUM = re.compile(r"[^a-z0-9]")
logger = logging.getLogger(__name__)


def fetch_json_with_retry(
    urls: List[str], headers: Optional[Dict[str, str]] = None, max_retries: int = 2, backoff_factor: float = 0.4
) -> Tuple[Optional[Any], Optional[str]]:
    """
    Realiza requisição HTTP resiliente com retry, exponential backoff e fallback entre múltiplos mirrors.
    Trata 403, 429, 503 e timeouts de rede sem quebrar a execução.
    """
    req_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "cross-site",
    }
    if headers:
        req_headers.update(headers)

    for url in urls:
        for attempt in range(max_retries + 1):
            try:
                resp = requests.get(url, headers=req_headers, impersonate="chrome", timeout=8)

                if resp.status_code == 200:
                    return resp.json(), url
                elif resp.status_code in [403, 429, 503]:
                    time.sleep(backoff_factor * (2**attempt))
                    continue
            except Exception:
                time.sleep(backoff_factor * (2**attempt))
                continue
    return None, None


# ==========================================================
# DIAS DA SEMANA PADRONIZADOS
# 0 = Segunda, 1 = Terça, 2 = Quarta, 3 = Quinta, 4 = Sexta, 5 = Sábado, 6 = Domingo
# ==========================================================
WEEKDAY_NAMES_PT = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo"]

def _load_static_catalog_json(filename: str) -> Dict[str, Any]:
    path = get_resource_path(os.path.join("static_data", filename))
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


_CHARACTER_SEEDS = _load_static_catalog_json("character_seeds.json")

GENSHIN_CHARACTERS_SEED = _CHARACTER_SEEDS.get("GENSHIN_CHARACTERS_SEED", {})
HSR_CHARACTERS_SEED = _CHARACTER_SEEDS.get("HSR_CHARACTERS_SEED", {})
ZZZ_CHARACTERS_SEED = _CHARACTER_SEEDS.get("ZZZ_CHARACTERS_SEED", {})

# Manifestos antigos guardavam materiais adivinhados por elemento; hoje eles vêm de `progression_{jogo}.json`
_LEGACY_MATERIAL_KEY = re.compile(
    r"^(talent_|calyx_|chip_type|boss_|core_skill_mat|expert_key|stagnant_|echo_|weekly_|enemy_|"
    r"local_specialty|specialty_icon|crown_|domain_days|schedule_type)"
)


def _without_materials(entry: Dict[str, Any]) -> Dict[str, Any]:
    return {key: value for key, value in entry.items() if not _LEGACY_MATERIAL_KEY.match(key)}


class StaticDataManager:
    def __init__(self):
        self.data_dir = STATIC_DATA_DIR
        self._ensure_cache_dir()
        self._cache = {"genshin": {}, "hsr": {}, "zzz": {}, "schedules": {}}
        self.load_all()

    def _ensure_cache_dir(self):
        os.makedirs(self.data_dir, exist_ok=True)

    def _get_file_path(self, key: str) -> str:
        return os.path.join(self.data_dir, f"{key}_manifest.json")

    def init_seed_files_if_missing(self):
        """Garante que os arquivos JSON de seed existam no disco."""
        files_to_seed = {
            "genshin": {"characters": GENSHIN_CHARACTERS_SEED},
            "hsr": {"characters": HSR_CHARACTERS_SEED},
            "zzz": {"characters": ZZZ_CHARACTERS_SEED},
        }
        for game_id, payload in files_to_seed.items():
            path = self._get_file_path(game_id)
            if not os.path.exists(path) or os.path.getsize(path) < 10:
                atomic_write_json(path, payload)

    def load_all(self):
        """Carrega todos os dados do disco ou inicializa seeds em memória."""
        self.init_seed_files_if_missing()
        for game_id in ["genshin", "hsr", "zzz"]:
            path = self._get_file_path(game_id)
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        self._cache[game_id] = json.load(f)
                except Exception:
                    self._cache[game_id] = self._get_fallback_seed(game_id)
            else:
                self._cache[game_id] = self._get_fallback_seed(game_id)

    def _get_fallback_seed(self, game_id: str) -> Dict[str, Any]:
        if game_id == "genshin":
            return {"characters": GENSHIN_CHARACTERS_SEED}
        elif game_id == "hsr":
            return {"characters": HSR_CHARACTERS_SEED}
        elif game_id == "zzz":
            return {"characters": ZZZ_CHARACTERS_SEED}
        return {}

    def get_character_profile(self, game_id: str, char_name_or_id: str) -> Optional[Dict[str, Any]]:
        """
        Busca o perfil completo de materiais e rotinas de farm de um personagem.
        Retorna nomes específicos dos 3 tiers de livros/rastros/chips, drop de chefe com ícone,
        especialidade local com ícone, chefe semanal com ícone e drops de monstros (1★, 2★, 3★).
        """
        g = game_id.lower().strip()
        if g not in self._cache:
            return None

        chars_dict = self._cache[g].get("characters", {})
        query = char_name_or_id.lower().strip().replace(" ", "_").replace("•", "").replace("'", "")
        q_clean = _RE_NON_ALNUM.sub("", char_name_or_id.lower())

        found_item = None
        # 1. Busca direta por ID, chave ou apelido
        if query.isdigit():
            return self.get_character_by_hoyolab_id(g, query)
        if query in chars_dict:
            found_item = dict(chars_dict[query])
        elif exact := [
            v
            for k, v in chars_dict.items()
            if q_clean and q_clean in {_RE_NON_ALNUM.sub("", str(n).lower()) for n in (k, v.get("name"), *(v.get("aliases") or []))}
        ]:
            found_item = dict(self._pick_owned_form(g, exact))
        else:
            # 2. Busca por matching flexível de nome
            for k, v in chars_dict.items():
                name_clean = v.get("name", "").lower().replace(" ", "_").replace("•", "").replace("'", "")
                k_clean = _RE_NON_ALNUM.sub("", k.lower())
                vn_clean = _RE_NON_ALNUM.sub("", v.get("name", "").lower())
                if (
                    query == name_clean
                    or k_clean == q_clean
                    or vn_clean == q_clean
                    or (len(q_clean) >= 3 and (q_clean in k_clean or k_clean in q_clean or q_clean in vn_clean or vn_clean in q_clean))
                    or query in name_clean
                    or name_clean in query
                    or k == query
                ):
                    found_item = dict(v)
                    break

        # Fallback nos seeds mestres se não encontrado no cache sincronizado
        if not found_item:
            seed_dict = self._get_fallback_seed(g).get("characters", {})
            if query in seed_dict:
                found_item = dict(seed_dict[query])
            else:
                for k, v in seed_dict.items():
                    name_clean = v.get("name", "").lower().replace(" ", "_").replace("•", "").replace("'", "")
                    k_clean = _RE_NON_ALNUM.sub("", k.lower())
                    vn_clean = _RE_NON_ALNUM.sub("", v.get("name", "").lower())
                    if (
                        query == name_clean
                        or k_clean == q_clean
                        or vn_clean == q_clean
                        or (len(q_clean) >= 3 and (q_clean in k_clean or k_clean in q_clean or q_clean in vn_clean or vn_clean in q_clean))
                        or query in name_clean
                        or name_clean in query
                        or k == query
                    ):
                        found_item = dict(v)
                        break

        if not found_item:
            return None

        return self._enrich_character_profile(g, found_item)

    @staticmethod
    def _pick_owned_form(game_id: str, forms: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Desbravador e 7 de Março têm uma entrada por Caminho com o mesmo nome: vale a forma da conta."""
        if len(forms) > 1:
            try:
                import database

                owned = {str(c.get("id")) for c in database.get_roster_data(game_id) or []}
                for form in forms:
                    if owned.intersection({str(form.get("hoyolab_id")), *(form.get("alt_ids") or [])}):
                        return form
            except Exception as exc:
                logger.warning("[MANIFESTO] Roster indisponível para escolher a forma: %s", exc)
        return forms[0]

    def _enrich_character_profile(self, game_id: str, item: Dict[str, Any]) -> Dict[str, Any]:
        """Junta ao cadastro os materiais oficiais do personagem. Sem registro por ID, os campos ficam ausentes."""
        from calculators import progression

        profile = _without_materials(item)
        char_key = str(item.get("id") or "")
        official_id = str(item.get("hoyolab_id") or "")
        if game_id == "genshin" and item.get("form_of") == "traveler":
            official_id = "10000007"
        entry = progression.find_character(
            game_id, official_id or char_key, str(item.get("name") or ""), str(item.get("element") or "")
        )
        groups = progression.character_materials(game_id, entry)
        profile["materials_known"] = bool(groups)

        def put(prefix: str, item_id: str) -> None:
            info = progression.item_info(game_id, item_id)
            profile[f"{prefix}_name"], profile[f"{prefix}_icon"] = info["name"], info["icon"]

        # Os tiers seguem a raridade: verde, azul e roxo, também no ZZZ, que numera de 1 a 3
        for role, prefix, tiers in (("talent", "talent_tier", (2, 3, 4)), ("enemy", "enemy_tier", (1, 2, 3))):
            by_rarity: Dict[int, str] = {}
            for item_id in groups.get(role, []):
                by_rarity.setdefault(int(progression.item_info(game_id, item_id).get("rarity") or 0), item_id)
            for tier, item_id in zip(tiers, (by_rarity[r] for r in sorted(by_rarity))):
                put(f"{prefix}{tier}", item_id)
        for role, prefix in (
            ("boss", "boss_mat"),
            ("weekly", "weekly_boss_mat"),
            ("specialty", "local_specialty"),
            ("crown", "crown_mat"),
        ):
            if groups.get(role):
                put(prefix, groups[role][-1])
                profile[prefix] = profile[f"{prefix}_name"]
        if groups.get("seal"):
            put("promotion_seal", groups["seal"][-1])
        books = groups.get("talent", [])
        if books:
            profile["talent_book"] = profile.get("talent_tier4_name") or ""
        profile["domain_days"] = progression.material_open_days(game_id, books)
        profile["talent_domain"] = progression.domain_of(game_id, books[-1]).get("name", "") if books else ""
        profile["open_today"] = self._is_character_farm_open_today(game_id, profile)
        return profile

    def _is_character_farm_open_today(
        self, game_id: str, char_data: Dict[str, Any], weekday: Optional[int] = None
    ) -> bool:
        """O domínio de talento do personagem abre no dia? Só Genshin tem rotação; sem dias conhecidos, não."""
        if game_id != "genshin":
            return True
        if weekday is None:
            weekday = datetime.now().weekday()
        return weekday in (char_data.get("domain_days") or [])

    def get_daily_farm_schedule(self, game_id: str, weekday: Optional[int] = None) -> Dict[str, Any]:
        """Agenda de domínios e materiais abertos no dia."""
        from calculators import progression

        g = game_id.lower().strip()
        if weekday is None:
            weekday = datetime.now().weekday()
        characters = [
            self._enrich_character_profile(g, c) for c in self._cache.get(g, {}).get("characters", {}).values()
        ]
        schedule = {
            "game_id": g,
            "weekday": weekday,
            "weekday_name": WEEKDAY_NAMES_PT[weekday],
            "is_all_open_sunday": g != "genshin" or weekday == 6,
            "open_talents": [],
            "open_weapons": [],
            "farmable_characters": sorted(
                {c["name"] for c in characters if c.get("name") and self._is_character_farm_open_today(g, c, weekday)}
            ),
        }
        if g != "genshin":
            return schedule
        for domain in progression.load_progression(g).get("domains") or []:
            if weekday not in domain["days"]:
                continue
            top = progression.item_info(g, domain["items"][-1]).get("name", "")
            row = {"domain": domain["name"], "material": top}
            if domain["kind"] == "weapon":
                schedule["open_weapons"].append(row)
                continue
            books = set(domain["items"])
            row["characters"] = sorted(
                {
                    entry["name"]
                    for entry in progression.load_progression(g)["characters"].values()
                    if books.intersection((entry.get("mats") or {}).values())
                }
            )
            schedule["open_talents"].append(row)
        return schedule

    def get_all_characters(self, game_id: str) -> List[Dict[str, Any]]:
        """Retorna a lista completa de personagens conhecidos com seus materiais."""
        g = game_id.lower().strip()
        if g not in self._cache:
            return []
        chars_dict = self._cache[g].get("characters", {})
        result = []
        for _, c in chars_dict.items():
            result.append(self._enrich_character_profile(g, dict(c)))
        return sorted(result, key=lambda x: x.get("name", ""))

    def sync_upstream_data(self, game_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Sincroniza os manifestos estáticos com repositórios GitHub Datamines / CDNs / HoYoWiki.
        Possui fallback automático para a base local ou seed em caso de timeout ou indisponibilidade.
        """
        target_games = [game_id.lower().strip()] if game_id else ["hsr", "genshin", "zzz"]
        sync_results = {}

        for g in target_games:
            if g == "hsr":
                res = self._sync_hsr()
            elif g == "genshin":
                res = self._sync_genshin()
            elif g == "zzz":
                res = self._sync_zzz()
            else:
                continue

            sync_results[g] = res

        try:
            from scrapers.scraper_progression import sync_progression

            sync_results["progression"] = sync_progression(target_games)
        except Exception as exc:
            logger.warning("[PROGRESSO] Custos não atualizados: %s", exc)

        try:
            from scrapers.character_roles_scraper import sync_character_roles
            from scrapers.endgame_cycles_scraper import sync_endgame_cycles

            sync_results["character_roles"] = sync_character_roles(target_games)
            sync_results["endgame_cycles"] = sync_endgame_cycles(target_games)
        except Exception as exc:
            logger.warning("[ESTRATÉGIA] Funções e fraquezas não atualizadas: %s", exc)

        if "genshin" in target_games:
            try:
                from scrapers.genshin_subs_scraper import sync_genshin_substats

                sync_results["genshin_substats"] = sync_genshin_substats()
            except Exception as exc:
                logger.warning("[GUIA] Subs curados do Genshin não atualizados: %s", exc)

        try:
            sync_results["character_elements"] = self._sync_character_elements()
            mappings_count = self._sync_hoyolab_mappings(target_games)
            sync_results["hoyolab_mappings"] = mappings_count
        except Exception:
            pass

        try:
            from scrapers.endgame_icons_scraper import sync_endgame_icons

            endgame_icons = sync_endgame_icons(target_games)
            sync_results["endgame_icons"] = {g: len(v) for g, v in endgame_icons.items()}
        except Exception:
            pass

        try:
            from scrapers.role_icons_scraper import sync_role_icons

            role_icons = sync_role_icons(target_games)
            sync_results["role_icons"] = {g: len(v) for g, v in role_icons.items()}
        except Exception:
            pass

        try:
            from scrapers.resource_icons_scraper import sync_resource_icons

            resource_icons = sync_resource_icons(target_games)
            sync_results["resource_icons"] = {g: len(v) for g, v in resource_icons.items()}
        except Exception:
            pass

        try:
            from scrapers.equipment_effects_scraper import sync_equipment_effects

            equip_res = sync_equipment_effects(target_games)
            sync_results["equipment_effects"] = equip_res
            sync_results["weapon_rarities"] = self._sync_weapon_rarities()
        except Exception:
            pass

        try:
            from scrapers.gacha_catalog_scraper import sync_gacha_catalogs

            catalog_res = sync_gacha_catalogs(target_games)
            sync_results["gacha_catalogs"] = catalog_res
        except Exception:
            pass

        return sync_results

    def _finalize_characters(
        self, game_id: str, characters: Dict[str, Any], facts: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Valida o manifesto antes de gravar; o elemento do HoYoLAB tem a palavra final."""
        official = {cid: dict(data) for cid, data in facts.items()}
        try:
            import database

            for rc in database.get_roster_data(game_id) or []:
                if str(rc.get("element") or "none").lower() != "none":
                    official.setdefault(str(rc.get("id")), {})["element"] = normalize_element(game_id, rc["element"])
        except Exception as exc:
            logger.warning("[MANIFESTO] Roster de %s indisponível para conferir elementos: %s", game_id, exc)
        characters = {key: _without_materials(entry) for key, entry in characters.items()}
        mappings = _load_static_catalog_json("hoyolab_mappings.json").get(game_id, {})
        clean, _rejected = validate_characters(game_id, characters, official, mappings)
        if not clean:
            logger.error("[MANIFESTO] %s ficaria vazio após a validação; mantendo o anterior.", game_id)
            return characters
        return clean

    def _sync_weapon_rarities(self) -> int:
        """Completa weapon_rarities.json com toda arma do catálogo oficial de efeitos (nome PT, EN e raridade)."""
        path = os.path.join(self.data_dir, "weapon_rarities.json")
        rarities = _load_static_catalog_json("weapon_rarities.json")
        added = 0
        for game_id in ("hsr", "genshin", "zzz"):
            game = rarities.setdefault(game_id, {})
            known = {name for names in game.values() for name in names}
            weapons = _load_static_catalog_json(f"{game_id}_equipment_effects.json").get("weapons", {})
            for weapon in weapons.values():
                rarity = weapon.get("rarity")
                if rarity not in (1, 2, 3, 4, 5):
                    continue
                for name in (weapon.get("name"), *(weapon.get("aliases") or [])):
                    name = str(name or "").lower().strip()
                    if name and name not in known:
                        game.setdefault(str(rarity), []).append(name)
                        known.add(name)
                        added += 1
        if added:
            atomic_write_json(path, rarities, indent=2)
        return added

    def _sync_character_elements(self) -> int:
        """Corrige character_elements.json com o elemento já validado dos manifestos."""
        path = os.path.join(self.data_dir, "character_elements.json")
        elements = _load_static_catalog_json("character_elements.json")
        changed = 0
        for game_id, names in elements.items():
            official = {}
            for key, entry in (self._cache.get(game_id, {}).get("characters") or {}).items():
                for name in (key, entry.get("name"), *(entry.get("aliases") or [])):
                    official[_RE_NON_ALNUM.sub("", str(name or "").lower())] = entry.get("element")
            for name, current in names.items():
                right = official.get(_RE_NON_ALNUM.sub("", name.lower()))
                if right and right.lower() != str(current).lower():
                    names[name] = right.upper() if str(current).isupper() else right
                    changed += 1
        if changed:
            atomic_write_json(path, elements, indent=2)
        return changed

    def _sync_hsr(self) -> Dict[str, Any]:
        """Sincroniza dados de HSR a partir do Mar-7th/StarRailRes com múltiplos mirrors e retries."""
        endpoints = [
            "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/index_min/pt/characters.json",
            "https://cdn.jsdelivr.net/gh/Mar-7th/StarRailRes@master/index_min/pt/characters.json",
            "https://fastly.jsdelivr.net/gh/Mar-7th/StarRailRes@master/index_min/pt/characters.json",
        ]
        fetched_data, source_url = fetch_json_with_retry(endpoints)
        source_used = "StarRailRes (GitHub/CDN)" if fetched_data else None
        facts: Dict[str, Dict[str, Any]] = {}

        current_chars = dict(self._cache["hsr"].get("characters", HSR_CHARACTERS_SEED))

        if fetched_data and isinstance(fetched_data, dict):
            path_map = {
                "Warlock": "Nihility",
                "Warrior": "Destruction",
                "Rogue": "Hunt",
                "Mage": "Erudition",
                "Shaman": "Harmony",
                "Knight": "Preservation",
                "Priest": "Abundance",
                "Memory": "Remembrance",
            }
            elem_map = {"Thunder": "Lightning"}
            key_owner: Dict[str, str] = {}
            for cid, cinfo in fetched_data.items():
                name = cinfo.get("name", "")
                if not name:
                    continue
                form_path = path_map.get(cinfo.get("path", ""), cinfo.get("path", ""))
                if name == "{NICKNAME}":
                    # Um registro por Caminho; as duas versões do protagonista dividem a mesma forma
                    name = "Desbravador(a)"
                    safe_id = f"trailblazer_•_{form_path.lower()}"
                    if safe_id in key_owner:
                        twin_ids = current_chars[safe_id].setdefault("alt_ids", [])
                        if str(cid) not in twin_ids:
                            twin_ids.append(str(cid))
                        continue
                else:
                    safe_id = name.lower().replace(" ", "_").replace("•", "").replace("'", "")
                    if safe_id in key_owner:
                        # Mesmo nome com outro ID (7 de Março): a forma nova leva o Caminho na chave
                        safe_id = f"{safe_id}_•_{form_path.lower()}"
                key_owner[safe_id] = str(cid)
                rarity = cinfo.get("rarity", 5)
                if isinstance(rarity, str) and rarity.isdigit():
                    rarity = int(rarity)

                existing = current_chars.get(safe_id, {})
                raw_path = cinfo.get("path", existing.get("path", ""))
                norm_path = path_map.get(raw_path, raw_path)
                raw_elem = cinfo.get("element", existing.get("element", ""))
                norm_elem = elem_map.get(raw_elem, raw_elem)

                current_chars[safe_id] = {
                    "id": safe_id,
                    "name": name,
                    "rarity": rarity,
                    "element": norm_elem,
                    "path": norm_path,
                    "hoyolab_id": str(cid),
                    "icon": cinfo.get("icon", ""),
                }
                facts[str(cid)] = {"element": norm_elem, "path": norm_path, "rarity": rarity}

        # Retroalimenta entidades locais de HSR (SQLite Roster e guias de meta) no manifesto
        try:
            import database
            roster_chars = database.get_roster_data("hsr")
            meta_path_map = {}
            meta_md_path = os.path.join(database.BASE_DIR, "hsr", "meta_endgame_hsr.md")
            if os.path.exists(meta_md_path):
                with open(meta_md_path, "r", encoding="utf-8") as mf:
                    for mline in mf:
                        mm = re.search(r"-\s*([^(\n]+?)\s*\(\d+★\s*([^-]+?)\s*-\s*([^\)]+?)\)", mline)
                        if mm:
                            c_key = re.sub(r"[^a-z0-9]", "", mm.group(1).lower())
                            raw_p = mm.group(3).strip()
                            clean_p = re.split(r"[\s\(]", raw_p)[0].strip()
                            if clean_p:
                                meta_path_map[c_key] = clean_p.capitalize()

            for rc in roster_chars:
                r_name = rc.get("name", "").strip()
                r_id = str(rc.get("id") or rc.get("character_id") or "")
                if not r_name or not r_id:
                    continue
                safe_id = re.sub(r"[^a-z0-9_]", "", r_name.lower().replace(" ", "_")).strip("_")
                c_clean = re.sub(r"[^a-z0-9]", "", r_name.lower())

                already_exists = False
                for existing_k, existing_v in current_chars.items():
                    if existing_v.get("hoyolab_id") == r_id or existing_k == safe_id:
                        already_exists = True
                        break

                if not already_exists:
                    r_elem = str(rc.get("element") or "Quantum").capitalize()
                    r_path = rc.get("path") or meta_path_map.get(c_clean)
                    if not r_path:
                        for mpk, mpv in meta_path_map.items():
                            if mpk in c_clean or c_clean in mpk:
                                r_path = mpv
                                break
                    r_path = r_path or "Elation"

                    current_chars[safe_id] = {
                        "id": safe_id,
                        "name": r_name,
                        "rarity": int(rc.get("rarity") or 5),
                        "element": r_elem,
                        "path": r_path,
                        "hoyolab_id": r_id,
                        "icon": rc.get("icon", ""),
                    }
        except Exception as retro_err:
            print(f"[WARN] Falha ao retroalimentar manifesto HSR com dados locais: {retro_err}")

        current_chars = self._finalize_characters("hsr", current_chars, facts)
        payload = {"characters": current_chars}
        self._cache["hsr"] = payload

        try:
            atomic_write_json(self._get_file_path("hsr"), payload)
        except Exception:
            pass

        return {
            "status": "success" if source_used else "offline_ready",
            "source": source_used or "Local Seed/Cache",
            "character_count": len(current_chars),
            "updated_at": datetime.now().isoformat(),
        }

    def _sync_genshin(self) -> Dict[str, Any]:
        """Sincroniza manifestos de Genshin Impact consumindo EnkaNetwork Datamines, theBowja/genshin-db e integrando ao catálogo com fallback resiliente."""
        chars_endpoints = [
            "https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/characters.json",
            "https://cdn.jsdelivr.net/gh/EnkaNetwork/API-docs@master/store/characters.json",
        ]
        loc_endpoints = [
            "https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/loc.json",
            "https://cdn.jsdelivr.net/gh/EnkaNetwork/API-docs@master/store/loc.json",
        ]

        fetched_chars, _ = fetch_json_with_retry(chars_endpoints)
        fetched_loc, _ = fetch_json_with_retry(loc_endpoints)
        source_used = "EnkaNetwork & Open Datamines (GitHub/CDN)" if (fetched_chars and fetched_loc) else None

        current_chars = dict(GENSHIN_CHARACTERS_SEED)
        if "characters" in self._cache.get("genshin", {}):
            current_chars.update(self._cache["genshin"]["characters"])
        enka_weapon_ids = set()
        enka_elem_ids = set()

        if fetched_chars and fetched_loc:
            elem_map = {
                "Ice": "Cryo",
                "Fire": "Pyro",
                "Electric": "Electro",
                "Water": "Hydro",
                "Wind": "Anemo",
                "Rock": "Geo",
                "Grass": "Dendro",
            }
            weap_map = {
                "WEAPON_SWORD_ONE_HAND": "Sword",
                "WEAPON_CLAYMORE": "Claymore",
                "WEAPON_POLE": "Polearm",
                "WEAPON_BOW": "Bow",
                "WEAPON_CATALYST": "Catalyst",
            }
            loc_pt = fetched_loc.get("pt", {})
            loc_en = fetched_loc.get("en", {})

            for cid, cinfo in fetched_chars.items():
                name_hash = str(cinfo.get("NameTextMapHash", ""))
                name = loc_pt.get(name_hash) or loc_en.get(name_hash, "")
                if not name or "{" in name:
                    continue

                safe_id = name.lower().replace(" ", "_").replace("•", "").replace("'", "")
                if not is_official_id("genshin", str(cid).split("-")[0]):
                    continue
                rarity = 5 if str(cinfo.get("QualityType")).startswith("QUALITY_ORANGE") else 4
                elem = elem_map.get(cinfo.get("Element"), cinfo.get("Element", ""))
                weap = weap_map.get(cinfo.get("WeaponType"), cinfo.get("WeaponType", ""))
                if weap:
                    enka_weapon_ids.add(safe_id)
                if elem:
                    enka_elem_ids.add(safe_id)

                existing = current_chars.get(safe_id, GENSHIN_CHARACTERS_SEED.get(safe_id, {}))

                char_entry = {
                    "id": safe_id,
                    "name": name,
                    "rarity": rarity,
                    "element": elem or existing.get("element", "Anemo"),
                    "weapon": weap or existing.get("weapon", "Sword"),
                    "hoyolab_id": str(cid),
                    "enka_id": str(cid),
                    "side_icon": cinfo.get("SideIconName", ""),
                }

                current_chars[safe_id] = char_entry

        # Complementa personagens recentes presentes no catálogo Prydwen Genshin (ex.: Odette, Alyosha, Nicole, Prune)
        try:
            from scrapers.scraper_genshin import PrydwenGenshinScraper

            prydwen_chars = PrydwenGenshinScraper().get_character_list()
            if prydwen_chars:
                for pc in prydwen_chars:
                    p_name = str(pc.get("name") or "").strip()
                    if not p_name:
                        continue
                    safe_id = p_name.lower().replace(" ", "_").replace("•", "").replace("'", "")
                    p_weap = pc.get("weapon")
                    p_elem = pc.get("element")
                    p_rar = pc.get("rarity")
                    known_keys = {_RE_NON_ALNUM.sub("", a.lower()) for v in current_chars.values() for a in v.get("aliases") or []}
                    if safe_id not in current_chars and _RE_NON_ALNUM.sub("", safe_id) not in known_keys:
                        char_entry = {
                            "id": safe_id,
                            "name": p_name,
                            "rarity": p_rar if p_rar in (4, 5) else 5,
                            "element": p_elem or "Anemo",
                            "weapon": p_weap or "Sword",
                            "url": pc.get("url", ""),
                        }
                        current_chars[safe_id] = char_entry
                    elif safe_id in current_chars:
                        existing_c = current_chars[safe_id]
                        if p_weap and (not existing_c.get("weapon") or safe_id not in enka_weapon_ids):
                            existing_c["weapon"] = p_weap
                        if p_elem and (
                            not existing_c.get("element")
                            or (safe_id not in enka_elem_ids and not safe_id.startswith("traveler"))
                        ):
                            existing_c["element"] = p_elem
                        if p_rar in (4, 5) and not existing_c.get("rarity"):
                            existing_c["rarity"] = p_rar
        except Exception:
            pass

        # Reconcilia IDs oficiais via genshin.py CHARACTER_NAMES e roster local (corrige IDs sintéticos/novos personagens)
        facts: Dict[str, Dict[str, Any]] = {}
        try:
            name_to_official_id = {}
            try:
                from genshin.models.genshin.constants import CHARACTER_NAMES

                en_names = CHARACTER_NAMES.get("en-us", {})
                pt_names = CHARACTER_NAMES.get("pt-pt", {})
                for cid_num, db_ch in en_names.items():
                    cid_s = str(cid_num).strip()
                    if not cid_s.isdigit():
                        continue
                    n_en = str(getattr(db_ch, "name", "") or "").strip()
                    if getattr(db_ch, "element", ""):
                        facts[cid_s] = {
                            "element": normalize_element("genshin", db_ch.element),
                            "rarity": int(getattr(db_ch, "rarity", 0) or 0) % 100 or None,
                        }
                    if n_en:
                        name_to_official_id[n_en.lower()] = cid_s
                        name_to_official_id[re.sub(r"[^a-z0-9]", "", n_en.lower())] = cid_s
                    db_pt = pt_names.get(cid_num)
                    if db_pt and getattr(db_pt, "name", None):
                        n_pt = str(db_pt.name).strip()
                        name_to_official_id[n_pt.lower()] = cid_s
                        name_to_official_id[re.sub(r"[^a-z0-9]", "", n_pt.lower())] = cid_s
            except Exception:
                pass

            try:
                import database

                for rc in database.get_roster_data("genshin") or []:
                    r_id = str(rc.get("id") or rc.get("character_id") or "").strip()
                    r_name = str(rc.get("name") or "").strip()
                    if r_id.isdigit() and r_name:
                        name_to_official_id.setdefault(r_name.lower(), r_id)
                        name_to_official_id.setdefault(re.sub(r"[^a-z0-9]", "", r_name.lower()), r_id)
            except Exception:
                pass

            # Instalação limpa: a lista da genshin.py ainda não traz os personagens mais novos
            for c_id, c_key in _load_static_catalog_json("hoyolab_mappings.json").get("genshin", {}).items():
                name_to_official_id.setdefault(re.sub(r"[^a-z0-9]", "", str(c_key).lower()), str(c_id))

            for c_key, c_val in current_chars.items():
                if not isinstance(c_val, dict):
                    continue
                c_nm = str(c_val.get("name") or c_key).strip()
                official_id = (
                    name_to_official_id.get(c_nm.lower())
                    or name_to_official_id.get(re.sub(r"[^a-z0-9]", "", c_nm.lower()))
                    or name_to_official_id.get(re.sub(r"[^a-z0-9]", "", c_key.lower()))
                )
                if official_id:
                    c_val["hoyolab_id"] = official_id
                    c_val["enka_id"] = official_id
        except Exception:
            pass

        current_chars = self._finalize_characters("genshin", current_chars, facts)
        payload = {"characters": current_chars}
        self._cache["genshin"] = payload

        try:
            atomic_write_json(self._get_file_path("genshin"), payload)
        except Exception:
            pass

        return {
            "status": "success" if source_used else "offline_ready",
            "source": source_used or "Local Structured Seed/Datamine",
            "character_count": len(current_chars),
            "updated_at": datetime.now().isoformat(),
        }

    def _sync_zzz(self) -> Dict[str, Any]:
        """Sincroniza manifestos de Zenless Zone Zero consumindo Prydwen e datamines abertos."""
        current_chars = dict(self._cache["zzz"].get("characters", ZZZ_CHARACTERS_SEED))
        source_used = None

        try:
            from scrapers import PrydwenZZZScraper

            scraper = PrydwenZZZScraper()
            agent_list = scraper.get_agent_list()
            if agent_list and len(agent_list) > 0:
                source_used = "Prydwen ZZZ Live Catalog"
                for ag in agent_list:
                    ag_name = ag.get("name", "").strip()
                    if not ag_name:
                        continue
                    safe_id = ag_name.lower().replace(" ", "_").replace("•", "").replace("'", "").replace(":", "")
                    ag_spec = ag.get("specialty")
                    ag_elem = ag.get("element")
                    ag_rar = ag.get("rarity")
                    if safe_id not in current_chars:
                        current_chars[safe_id] = {
                            "id": safe_id,
                            "name": ag_name,
                            "rarity": ag_rar if ag_rar in (4, 5) else 5,
                            "element": ag_elem or "Physical",
                            "specialty": ag_spec or "Attack",
                            "url": ag.get("url", ""),
                        }
                    else:
                        existing = current_chars[safe_id]
                        if ag.get("url") and not existing.get("url"):
                            existing["url"] = ag["url"]
                        if ag_spec:
                            existing["specialty"] = ag_spec
                        if ag_elem:
                            existing["element"] = ag_elem
                        if ag_rar in (4, 5):
                            existing["rarity"] = ag_rar
        except Exception:
            pass

        facts: Dict[str, Dict[str, Any]] = {}
        # Reconcilia hoyolab_id oficiais de ZZZ via EnkaNetwork (avatars.json + locs.json) e roster local
        try:
            enka_av_endpoints = [
                "https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/avatars.json",
                "https://cdn.jsdelivr.net/gh/EnkaNetwork/API-docs@master/store/zzz/avatars.json",
            ]
            enka_loc_endpoints = [
                "https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/zzz/locs.json",
                "https://cdn.jsdelivr.net/gh/EnkaNetwork/API-docs@master/store/zzz/locs.json",
            ]
            zzz_av, _ = fetch_json_with_retry(enka_av_endpoints)
            zzz_loc, _ = fetch_json_with_retry(enka_loc_endpoints)
            names_by_id: Dict[str, List[str]] = {}
            if isinstance(zzz_av, dict) and isinstance(zzz_loc, dict):
                for aid, ainfo in zzz_av.items():
                    aid_s = str(aid).strip()
                    if not aid_s.isdigit() or not isinstance(ainfo, dict):
                        continue
                    names_by_id[aid_s] = [
                        str((zzz_loc.get(lang) or {}).get(ainfo.get("Name", ""), "")) for lang in ("en", "pt")
                    ]
                    facts[aid_s] = {
                        # O último elemento é o base; o primeiro pode ser a variante exclusiva (Frost, Auric Ink)
                        "element": normalize_element("zzz", (ainfo.get("ElementTypes") or [""])[-1]),
                        "rarity": 5 if ainfo.get("Rarity") == 4 else 4,
                        "specialty": ainfo.get("ProfessionType"),
                    }
                if names_by_id and not source_used:
                    source_used = "EnkaNetwork ZZZ Avatars"

            try:
                import database

                for rc in database.get_roster_data("zzz") or []:
                    r_id = str(rc.get("id") or rc.get("character_id") or "").strip()
                    if r_id.isdigit() and rc.get("name"):
                        names_by_id.setdefault(r_id, []).append(str(rc["name"]))
            except Exception:
                pass

            if names_by_id:
                assign_ids_by_name(current_chars, names_by_id)
        except Exception:
            pass

        current_chars = self._finalize_characters("zzz", current_chars, facts)
        payload = {"characters": current_chars}
        self._cache["zzz"] = payload

        try:
            atomic_write_json(self._get_file_path("zzz"), payload)
        except Exception:
            pass

        return {
            "status": "success" if source_used else "offline_ready",
            "source": source_used or "Local Structured Seed/Datamine",
            "character_count": len(current_chars),
            "updated_at": datetime.now().isoformat(),
        }

    def _sync_hoyolab_mappings(self, target_games: Optional[List[str]] = None) -> Dict[str, int]:
        """Reconcilia e salva static_data/hoyolab_mappings.json dinamicamente a partir dos manifestos, genshin.py e rosters."""
        games = target_games or ["hsr", "genshin", "zzz"]
        target_dir = os.path.dirname(self._get_file_path("hsr"))
        mappings_path = os.path.join(target_dir, "hoyolab_mappings.json")
        existing = {"hsr": {}, "genshin": {}, "zzz": {}}
        if os.path.exists(mappings_path):
            try:
                with open(mappings_path, "r", encoding="utf-8") as mf:
                    loaded = json.load(mf)
                    if isinstance(loaded, dict):
                        for k in ("hsr", "genshin", "zzz"):
                            if isinstance(loaded.get(k), dict):
                                existing[k] = dict(loaded[k])
            except Exception:
                pass

        import unicodedata

        def _slugify(name: str) -> str:
            ascii_s = unicodedata.normalize("NFKD", str(name or "")).encode("ASCII", "ignore").decode("utf-8")
            s = re.sub(r"[^a-z0-9]+", "_", ascii_s.lower().strip()).strip("_")
            return s

        aliases_all = {}
        aliases_path = os.path.join(target_dir, "character_aliases.json")
        if os.path.exists(aliases_path):
            try:
                with open(aliases_path, "r", encoding="utf-8") as af:
                    aliases_all = json.load(af)
            except Exception:
                aliases_all = {}

        hsr_tb_elem_to_path = {
            "physical": "trailblazer_•_destruction",
            "fire": "trailblazer_•_preservation",
            "imaginary": "trailblazer_•_harmony",
            "ice": "trailblazer_•_remembrance",
            "lightning": "trailblazer_•_elation",
        }

        counts = {}
        for g in games:
            rebuilt: Dict[str, str] = {}
            g_aliases = aliases_all.get(g, {}) if isinstance(aliases_all, dict) else {}
            g_aliases_norm = {_slugify(k): v for k, v in g_aliases.items() if _slugify(k)}

            def _canonical_slug(raw_name: str, fallback_elem: str = "") -> str:
                raw_low = str(raw_name or "").lower().strip()
                if g == "hsr" and ("desbravador" in raw_low or "trailblazer" in raw_low):
                    el_key = _slugify(fallback_elem)
                    if el_key in hsr_tb_elem_to_path:
                        return hsr_tb_elem_to_path[el_key]
                if raw_low in g_aliases:
                    return g_aliases[raw_low]
                sl = _slugify(raw_name)
                if sl in g_aliases:
                    return g_aliases[sl]
                if sl in g_aliases_norm:
                    return g_aliases_norm[sl]
                return sl

            known_slugs = set(g_aliases.values())

            def _form_slug(slug: str, path: str) -> str:
                """'march_7th' + Hunt -> 'march_7th_•_the_hunt' quando essa forma existe como guia próprio."""
                for candidate in (f"{slug}_•_{path.lower()}", f"{slug}_•_the_{path.lower()}"):
                    if path and candidate in known_slugs:
                        return candidate
                return slug

            # 1. Manifestos estáticos (StarRailRes / Enka / Prydwen)
            m_chars = self._cache.get(g, {}).get("characters", {})
            for mk, mv in m_chars.items():
                if not isinstance(mv, dict):
                    continue
                hid = str(mv.get("hoyolab_id") or mv.get("enka_id") or "").strip()
                if not hid.isdigit() or hid == "9999" or (g == "genshin" and int(hid) >= 10000900):
                    continue
                # Chave com Caminho ('7_de_março_•_hunt'): o apelido é do personagem, a forma entra em seguida
                slug = _canonical_slug(str(mk).split("_•_")[0], str(mv.get("element") or ""))
                slug = _form_slug(slug, str(mv.get("path") or ""))
                owner = next((i for i, s in rebuilt.items() if s == slug and i != hid), None)
                if owner and mk != slug:
                    # Apelido genérico já pertence a outro ID (Billy x Billy Estelar): fica a chave própria
                    logger.warning("[MAPA] %s: %s e %s disputam '%s'; usando '%s'.", g, owner, hid, slug, mk)
                    slug = str(mk)
                if slug:
                    for own_id in (hid, *(mv.get("alt_ids") or [])):
                        rebuilt[own_id] = slug

            # 2. Para Genshin, sobrepõe nomes oficiais em inglês do genshin.py (100% canônico)
            if g == "genshin":
                try:
                    from genshin.models.genshin.constants import CHARACTER_NAMES

                    for cid_num, db_ch in CHARACTER_NAMES.get("en-us", {}).items():
                        cid_s = str(cid_num).strip()
                        n_en = str(getattr(db_ch, "name", "") or "").strip()
                        if cid_s.isdigit() and n_en and "traveler" not in n_en.lower():
                            rebuilt[cid_s] = _canonical_slug(n_en)
                except Exception:
                    pass

            # 3. Roster real do jogador (SQLite / JSON) garante cobertura de personagens novos sem quebrar slugs canônicos
            try:
                import database

                for rc in database.get_roster_data(g) or []:
                    r_id = str(rc.get("id") or rc.get("character_id") or "").strip()
                    r_name = str(rc.get("name") or "").strip()
                    r_elem = str(rc.get("element") or "").strip()
                    if r_id.isdigit() and r_name and r_id not in rebuilt:
                        slug = _canonical_slug(r_name, r_elem)
                        if slug:
                            rebuilt[r_id] = slug
            except Exception:
                pass

            # 4. Preserva entradas canônicas já conhecidas ausentes no rebuilt
            for old_id, old_slug in (existing.get(g) or {}).items():
                if old_id not in rebuilt and old_slug:
                    rebuilt[old_id] = _canonical_slug(old_slug)

            if rebuilt:
                existing[g] = dict(sorted(rebuilt.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999999999))
                counts[g] = len(existing[g])
            else:
                counts[g] = len(existing.get(g, {}))

        try:
            atomic_write_json(mappings_path, existing, indent=4)
            try:
                import meta_comparator

                meta_comparator._CACHE.pop("hoyolab_mappings.json", None)
            except Exception:
                pass
        except Exception:
            pass

        return counts

    def get_character_by_hoyolab_id(self, game_id: str, hoyolab_id: str) -> Optional[Dict[str, Any]]:
        """Localiza personagem diretamente pelo ID numérico oficial da HoYoverse/HoYoLAB."""
        g = game_id.lower().strip()
        if g not in self._cache:
            return None
        hid_str = str(hoyolab_id).strip()
        chars = self._cache[g].get("characters", {})
        for _, cdata in chars.items():
            if hid_str in (str(cdata.get("hoyolab_id", "")), str(cdata.get("enka_id", "")), *(cdata.get("alt_ids") or [])):
                return self._enrich_character_profile(g, dict(cdata))
        return None

    def get_sync_status(self) -> Dict[str, Any]:
        """Retorna o sumário de integridade e contagem de itens dos dados estáticos."""
        return {
            "genshin": {
                "characters": len(self._cache["genshin"].get("characters", {})),
                "domains_active": True,
                "offline_ready": True,
            },
            "hsr": {"characters": len(self._cache["hsr"].get("characters", {})), "offline_ready": True},
            "zzz": {"characters": len(self._cache["zzz"].get("characters", {})), "offline_ready": True},
            "last_check": datetime.now().isoformat(),
        }


# Instância Singleton global
static_data_manager = StaticDataManager()
