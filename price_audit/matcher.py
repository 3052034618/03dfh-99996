import json
from typing import Dict, List, Optional
from pathlib import Path

from .utils import normalize_text
from .config import ALIASES_FILE


class AliasMatcher:
    def __init__(self):
        self._alias_map: Dict[str, str] = {}
        self._project_names: Dict[str, str] = {}
        self._load_aliases()

    def _load_aliases(self):
        if ALIASES_FILE.exists():
            try:
                with open(ALIASES_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for item in data.get("aliases", []):
                    code = item.get("code", "")
                    name = item.get("name", "")
                    aliases = item.get("aliases", [])
                    self._project_names[code] = name
                    norm_name = normalize_text(name)
                    if norm_name:
                        self._alias_map[norm_name] = code
                    for alias in aliases:
                        norm_alias = normalize_text(alias)
                        if norm_alias:
                            self._alias_map[norm_alias] = code
            except (json.JSONDecodeError, IOError):
                pass

    def save_aliases(self):
        ALIASES_FILE.parent.mkdir(parents=True, exist_ok=True)
        alias_list = []
        codes = set(self._project_names.keys())
        for code in codes:
            name = self._project_names.get(code, "")
            aliases = []
            for norm_text, c in self._alias_map.items():
                if c == code and norm_text != normalize_text(name):
                    aliases.append(norm_text)
            alias_list.append({
                "code": code,
                "name": name,
                "aliases": aliases
            })
        with open(ALIASES_FILE, "w", encoding="utf-8") as f:
            json.dump({"aliases": alias_list}, f, ensure_ascii=False, indent=2)

    def add_alias(self, project_code: str, project_name: str, alias: str):
        self._project_names[project_code] = project_name
        norm_alias = normalize_text(alias)
        if norm_alias:
            self._alias_map[norm_alias] = project_code

    def match(self, project_name: str) -> Optional[str]:
        if not project_name:
            return None

        norm_name = normalize_text(project_name)
        if norm_name in self._alias_map:
            return self._alias_map[norm_name]

        for norm_alias, code in self._alias_map.items():
            if norm_name and norm_alias and (norm_name in norm_alias or norm_alias in norm_name):
                return code

        return None

    def match_with_score(self, project_name: str) -> Optional[tuple]:
        if not project_name:
            return None

        norm_name = normalize_text(project_name)
        if not norm_name:
            return None

        if norm_name in self._alias_map:
            return (self._alias_map[norm_name], 1.0)

        best_code = None
        best_score = 0.0

        for norm_alias, code in self._alias_map.items():
            if not norm_alias:
                continue
            if norm_name == norm_alias:
                score = 1.0
            elif norm_name in norm_alias or norm_alias in norm_name:
                overlap = len(set(norm_name) & set(norm_alias))
                total = len(set(norm_name) | set(norm_alias))
                score = overlap / total if total > 0 else 0
                if score > 0.5:
                    score = 0.6 + score * 0.3
            else:
                common_chars = sum(1 for c in norm_name if c in norm_alias)
                score = common_chars / max(len(norm_name), len(norm_alias)) if norm_name else 0

            if score > best_score:
                best_score = score
                best_code = code

        if best_score >= 0.4:
            return (best_code, best_score)
        return None

    def get_all_aliases(self) -> Dict[str, List[str]]:
        result = {}
        for code, name in self._project_names.items():
            aliases = []
            for norm_text, c in self._alias_map.items():
                if c == code and norm_text != normalize_text(name):
                    aliases.append(norm_text)
            result[code] = aliases
        return result
