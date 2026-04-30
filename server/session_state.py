from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any


def utc_now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


@dataclass
class CharacterSnapshot:
    character_id: str
    player_id: str
    name: str = ""
    class_value: str = ""
    level: int = 1
    attributes: dict[str, Any] = field(default_factory=dict)
    sheet_data: dict[str, Any] = field(default_factory=dict)
    image_path: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TokenState:
    token_id: str
    owner_player_id: str = ""
    character_id: str = ""
    name: str = ""
    class_value: str = ""
    level: int = 1
    image_path: str = ""
    x: float = 0.0
    y: float = 0.0
    size_cells: int = 1
    vision_cells: int = 6
    reveals_fog: bool = True
    combat_attr: str = ""
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FogState:
    enabled: bool = False
    revealed_cells: list[list[int]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RoomState:
    room_id: str
    created_at: str = field(default_factory=utc_now_iso)
    map_data: dict[str, Any] = field(default_factory=dict)
    dm_player_id: str = ""
    players: dict[str, dict[str, Any]] = field(default_factory=dict)
    characters: dict[str, CharacterSnapshot] = field(default_factory=dict)
    tokens: dict[str, TokenState] = field(default_factory=dict)
    fog: FogState = field(default_factory=FogState)
    forge_items: list[dict[str, Any]] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)
    rule_suggestions: list[dict[str, Any]] = field(default_factory=list)
    combat_state: dict[str, Any] = field(default_factory=dict)
    graveyard: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "room_id": self.room_id,
            "created_at": self.created_at,
            "map_data": self.map_data,
            "dm_player_id": self.dm_player_id,
            "players": self.players,
            "characters": {key: value.to_dict() for key, value in self.characters.items()},
            "tokens": {key: value.to_dict() for key, value in self.tokens.items()},
            "fog": self.fog.to_dict(),
            "forge_items": list(self.forge_items),
            "rules": list(self.rules),
            "rule_suggestions": list(self.rule_suggestions),
            "combat_state": dict(self.combat_state or {}),
            "graveyard": list(self.graveyard or []),
        }
