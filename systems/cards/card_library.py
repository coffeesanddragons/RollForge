from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from characterworkbench.ui.utils import saves_path


CARD_DECKS_DIR = saves_path("card_decks")
CARD_TYPE_VALUES = ("passive", "attack", "support", "buff", "reactive")
TARGET_TYPE_VALUES = ("self", "ally", "enemy", "any", "dead_ally", "dead_any")
TARGET_SCOPE_VALUES = ("single", "multi", "all")


def slugify_card_path(value: Any, fallback: str = "general") -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[^\w\s-]+", "", text, flags=re.UNICODE)
    text = re.sub(r"[\s-]+", "_", text, flags=re.UNICODE).strip("_")
    return text or fallback


def ensure_card_deck_dirs() -> str:
    os.makedirs(CARD_DECKS_DIR, exist_ok=True)
    return CARD_DECKS_DIR


def deck_storage_path(system_name: str, deck_name: str, subdeck_name: str = "") -> str:
    ensure_card_deck_dirs()
    system_slug = slugify_card_path(system_name, "custom_system")
    deck_slug = slugify_card_path(deck_name, "general")
    root = os.path.join(CARD_DECKS_DIR, system_slug, deck_slug)
    if str(subdeck_name or "").strip():
        root = os.path.join(root, slugify_card_path(subdeck_name, "base"))
    os.makedirs(root, exist_ok=True)
    return root


@dataclass
class CardDefinition:
    id: str
    name: str
    description: str = ""
    image: str = "cardskill.png"
    card_type: str = "attack"
    card_type_secondary: str = "none"
    card_state: str = "ready"
    rarity: str = "common"
    deck: str = "General"
    subdeck: str = ""
    source_system: str = "DungeonCraft"
    tags: list[str] = field(default_factory=list)
    class_filters: list[str] = field(default_factory=list)
    subclass_filters: list[str] = field(default_factory=list)
    level_min: int = 1
    requires_roll: bool = False
    roll_advantage: bool = False
    roll_disadvantage: bool = False
    recurrence_condition: str = ""
    recurrence_count: int = 0
    resistance_enabled: bool = False
    resistance_mode: str = "stay_alive"
    resistance_value: int = 1
    resistance_value_type: str = "flat"
    resistance_once: bool = True
    target_type: str = "enemy"
    target_scope: str = "single"
    combat_attr_override: str = ""
    damage_formula: str = ""
    heal_formula: str = ""
    hp_condition_enabled: bool = False
    hp_condition_value: int = 25
    hp_condition_op: str = "<="
    hit_count_formula: str = "1"
    range_cells: int = 0
    use_weapon_damage: bool = False
    requires_weapon: bool = False
    costs: dict[str, Any] = field(default_factory=dict)
    conditions: list[dict[str, Any]] = field(default_factory=list)
    effects: list[dict[str, Any]] = field(default_factory=list)
    effect_lines: list[dict[str, Any]] = field(default_factory=list)
    consume_action: bool = False
    action_cost: int = 1
    grants_actions: int = 0
    extra_attacks: int = 0
    extra_attack_condition: str = ""
    cooldown_rounds: int = 0
    cooldown_remaining: int = 0
    passive_mode: str = ""
    reactive_trigger: str = ""
    passive_on_hit: bool = False
    debuff_ac: int = 0
    debuff_duration: str = "1"
    debuff_duration_mode: str = "turn"
    stackable: bool = False
    enabled: bool = True
    ui: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_card_definition(payload: dict[str, Any] | None = None) -> CardDefinition:
    data = copy.deepcopy(dict(payload or {}))
    return CardDefinition(
        id=str(data.get("id") or data.get("card_id") or slugify_card_path(data.get("name"), "card")),
        name=str(data.get("name") or "Nueva carta"),
        description=str(data.get("description") or data.get("tooltip_text") or ""),
        image=str(data.get("image") or data.get("card_frame") or "cardskill.png"),
        card_type=_normalized_card_type(data.get("card_type")),
        card_type_secondary=str(data.get("card_type_secondary") or "none"),
        card_state=str(data.get("card_state") or "ready"),
        rarity=str(data.get("rarity") or "common"),
        deck=str(data.get("deck") or "General"),
        subdeck=str(data.get("subdeck") or ""),
        source_system=str(data.get("source_system") or data.get("system_name") or "DungeonCraft"),
        tags=[str(item).strip() for item in list(data.get("tags") or []) if str(item).strip()],
        class_filters=[str(item).strip() for item in list(data.get("class_filters") or []) if str(item).strip()],
        subclass_filters=[str(item).strip() for item in list(data.get("subclass_filters") or []) if str(item).strip()],
        level_min=max(1, _safe_int(data.get("level_min", data.get("NivelRequerido", 1)), 1)),
        requires_roll=bool(data.get("requires_roll", False)),
        roll_advantage=bool(data.get("roll_advantage", False)),
        roll_disadvantage=bool(data.get("roll_disadvantage", False)),
        recurrence_condition=str(data.get("recurrence_condition") or ""),
        recurrence_count=max(0, _safe_int(data.get("recurrence_count", 0), 0)),
        resistance_enabled=bool(data.get("resistance_enabled", False)),
        resistance_mode=str(data.get("resistance_mode") or "stay_alive"),
        resistance_value=max(0, _safe_int(data.get("resistance_value", 1), 1)),
        resistance_value_type=str(data.get("resistance_value_type") or "flat"),
        resistance_once=bool(data.get("resistance_once", True)),
        target_type=_normalized_target_type(data.get("target_type")),
        target_scope=_normalized_target_scope(data.get("target_scope")),
        combat_attr_override=str(data.get("combat_attr_override") or ""),
        damage_formula=str(data.get("damage_formula") or data.get("damage") or ""),
        heal_formula=str(data.get("heal_formula") or ""),
        hp_condition_enabled=bool(data.get("hp_condition_enabled", False)),
        hp_condition_value=max(0, _safe_int(data.get("hp_condition_value", 25), 25)),
        hp_condition_op=str(data.get("hp_condition_op") or "<="),
        hit_count_formula=str(data.get("hit_count_formula") or "1"),
        range_cells=max(0, _safe_int(data.get("range_cells", 0), 0)),
        use_weapon_damage=bool(data.get("use_weapon_damage", False)),
        requires_weapon=bool(data.get("requires_weapon", False)),
        costs=dict(data.get("costs") or {}),
        conditions=[dict(item or {}) for item in list(data.get("conditions") or [])],
        effects=[dict(item or {}) for item in list(data.get("effects") or [])],
        effect_lines=[dict(item or {}) for item in list(data.get("effect_lines") or [])],
        consume_action=bool(data.get("consume_action", False)),
        action_cost=max(1, _safe_int(data.get("action_cost", 1), 1)),
        grants_actions=max(0, _safe_int(data.get("grants_actions", 0), 0)),
        extra_attacks=max(0, _safe_int(data.get("extra_attacks", 0), 0)),
        extra_attack_condition=str(data.get("extra_attack_condition") or ""),
        cooldown_rounds=max(0, _safe_int(data.get("cooldown_rounds", data.get("Cooldown", 0)), 0)),
        cooldown_remaining=max(0, _safe_int(data.get("cooldown_remaining", 0), 0)),
        passive_mode=str(data.get("passive_mode") or ""),
        reactive_trigger=str(data.get("reactive_trigger") or ""),
        passive_on_hit=bool(data.get("passive_on_hit", False)),
        debuff_ac=_safe_int(data.get("debuff_ac", 0), 0),
        debuff_duration=str(data.get("debuff_duration") or "1"),
        debuff_duration_mode=str(data.get("debuff_duration_mode") or "turn"),
        stackable=bool(data.get("stackable", False)),
        enabled=bool(data.get("enabled", True)),
        ui=dict(data.get("ui") or {}),
        metadata=dict(data.get("metadata") or {}),
    )


def validate_card_definition(payload: dict[str, Any] | CardDefinition) -> tuple[bool, list[str]]:
    card = payload if isinstance(payload, CardDefinition) else build_card_definition(payload)
    errors: list[str] = []
    if not str(card.id or "").strip():
        errors.append("La carta necesita un id.")
    if not str(card.name or "").strip():
        errors.append("La carta necesita un nombre.")
    if card.card_type not in CARD_TYPE_VALUES:
        errors.append("Tipo de carta inválido.")
    if card.target_type not in TARGET_TYPE_VALUES:
        errors.append("target_type inválido.")
    if card.target_scope not in TARGET_SCOPE_VALUES:
        errors.append("target_scope inválido.")
    if card.level_min < 1:
        errors.append("El nivel mínimo no puede ser menor a 1.")
    if card.cooldown_rounds < 0 or card.cooldown_remaining < 0:
        errors.append("El cooldown no puede ser negativo.")
    if not str(card.deck or "").strip():
        errors.append("La carta debe pertenecer a un deck.")
    if not str(card.source_system or "").strip():
        errors.append("La carta debe indicar su sistema.")
    return len(errors) == 0, errors


def save_card_definition(payload: dict[str, Any] | CardDefinition) -> str:
    card = payload if isinstance(payload, CardDefinition) else build_card_definition(payload)
    valid, errors = validate_card_definition(card)
    if not valid:
        raise ValueError("; ".join(errors))
    target_dir = deck_storage_path(card.source_system, card.deck, card.subdeck)
    file_path = os.path.join(target_dir, f"{slugify_card_path(card.id or card.name, 'card')}.json")
    with open(file_path, "w", encoding="utf-8") as fh:
        json.dump(card.to_dict(), fh, ensure_ascii=False, indent=2)
    return file_path


def load_card_definition(path: str) -> CardDefinition | None:
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
    except Exception:
        return None
    try:
        return build_card_definition(payload)
    except Exception:
        return None


def load_cards_for_deck(system_name: str, deck_name: str, subdeck_name: str = "") -> list[dict[str, Any]]:
    folder = deck_storage_path(system_name, deck_name, subdeck_name)
    cards: list[dict[str, Any]] = []
    for filename in sorted(os.listdir(folder), key=lambda item: item.lower()):
        if not filename.lower().endswith(".json"):
            continue
        card = load_card_definition(os.path.join(folder, filename))
        if card is not None:
            cards.append(card.to_dict())
    return cards


def load_cards_for_actor(system_name: str, class_name: str, subclass_name: str = "", level: int = 1) -> list[dict[str, Any]]:
    deck_cards = load_cards_for_deck(system_name, class_name, subclass_name)
    if not deck_cards and str(subclass_name or "").strip():
        deck_cards = load_cards_for_deck(system_name, class_name, "")
    level = max(1, _safe_int(level, 1))
    class_norm = slugify_card_path(class_name, "")
    subclass_norm = slugify_card_path(subclass_name, "")
    filtered: list[dict[str, Any]] = []
    for raw_card in deck_cards:
        card = build_card_definition(raw_card)
        if not card.enabled:
            continue
        if card.level_min > level:
            continue
        if card.class_filters:
            allowed = {slugify_card_path(item, "") for item in card.class_filters}
            if class_norm and class_norm not in allowed:
                continue
        if card.subclass_filters and subclass_norm:
            allowed = {slugify_card_path(item, "") for item in card.subclass_filters}
            if subclass_norm not in allowed:
                continue
        filtered.append(card.to_dict())
    filtered.sort(key=lambda item: (int(item.get("level_min", 1) or 1), str(item.get("name", "")).lower()))
    return filtered


def list_available_decks(system_name: str = "") -> list[dict[str, str]]:
    ensure_card_deck_dirs()
    roots = []
    if str(system_name or "").strip():
        roots = [os.path.join(CARD_DECKS_DIR, slugify_card_path(system_name, "custom_system"))]
    else:
        roots = [os.path.join(CARD_DECKS_DIR, item) for item in os.listdir(CARD_DECKS_DIR)]
    decks: list[dict[str, str]] = []
    for system_root in roots:
        if not os.path.isdir(system_root):
            continue
        system_name_real = os.path.basename(system_root)
        for deck_name in sorted(os.listdir(system_root), key=lambda item: item.lower()):
            deck_path = os.path.join(system_root, deck_name)
            if not os.path.isdir(deck_path):
                continue
            subdirs = [item for item in os.listdir(deck_path) if os.path.isdir(os.path.join(deck_path, item))]
            if not subdirs:
                decks.append({"system": system_name_real, "deck": deck_name, "subdeck": ""})
                continue
            for subdeck_name in sorted(subdirs, key=lambda item: item.lower()):
                decks.append({"system": system_name_real, "deck": deck_name, "subdeck": subdeck_name})
    return decks


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value or default))
    except Exception:
        return int(default)


def _normalized_card_type(value: Any) -> str:
    raw = str(value or "attack").strip().lower()
    aliases = {
        "pasiva": "passive",
        "ataque": "attack",
        "apoyo": "support",
        "mejora": "buff",
        "reactiva": "reactive",
        "defensa": "reactive",
    }
    return aliases.get(raw, raw if raw in CARD_TYPE_VALUES else "attack")


def _normalized_target_type(value: Any) -> str:
    raw = str(value or "enemy").strip().lower()
    aliases = {
        "aliado": "ally",
        "enemigo": "enemy",
        "cualquiera": "any",
        "yo": "self",
        "aliado_caido": "dead_ally",
        "muerto_aliado": "dead_ally",
        "muerto_cualquiera": "dead_any",
    }
    return aliases.get(raw, raw if raw in TARGET_TYPE_VALUES else "enemy")


def _normalized_target_scope(value: Any) -> str:
    raw = str(value or "single").strip().lower()
    aliases = {
        "uno": "single",
        "unico": "single",
        "varios": "multi",
        "todos": "all",
    }
    return aliases.get(raw, raw if raw in TARGET_SCOPE_VALUES else "single")

