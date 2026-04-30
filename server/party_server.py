from __future__ import annotations

import argparse
import asyncio
import json
import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from server.session_state import CharacterSnapshot, RoomState, TokenState


def dumps(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")


def room_code() -> str:
    return secrets.token_hex(3).upper()


@dataclass(eq=False)
class ClientConnection:
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    player_id: str = ""
    room_id: str = ""
    role: str = "player"

    async def send(self, payload: dict[str, Any]) -> None:
        self.writer.write(dumps(payload))
        await self.writer.drain()

    def close(self) -> None:
        try:
            self.writer.close()
        except Exception:
            pass


class PartyServer:
    def __init__(self) -> None:
        self.rooms: dict[str, RoomState] = {}
        self.room_clients: dict[str, set[ClientConnection]] = {}
        self.pending_character_requests: dict[str, dict[str, dict[str, Any]]] = {}
        self._lock = asyncio.Lock()

    async def broadcast(self, room_id: str, payload: dict[str, Any], exclude: ClientConnection | None = None) -> None:
        clients = list(self.room_clients.get(room_id, set()))
        for client in clients:
            if exclude is not None and client is exclude:
                continue
            try:
                await client.send(payload)
            except Exception:
                self._discard_client(client)

    def _discard_client(self, client: ClientConnection) -> None:
        room_clients = self.room_clients.get(client.room_id)
        if room_clients and client in room_clients:
            room_clients.discard(client)
        client.close()

    def _clients_in_room(self, room_id: str) -> list[ClientConnection]:
        return list(self.room_clients.get(room_id, set()))

    def _find_dm_client(self, room_id: str) -> ClientConnection | None:
        room = self.rooms.get(room_id)
        if room is None:
            return None
        dm_player_id = str(room.dm_player_id or "")
        for client in self._clients_in_room(room_id):
            if client.player_id == dm_player_id:
                return client
        return None

    def _find_client_by_player(self, room_id: str, player_id: str) -> ClientConnection | None:
        for client in self._clients_in_room(room_id):
            if client.player_id == player_id:
                return client
        return None

    def _can_control_token(self, room: RoomState, client: ClientConnection, token: TokenState) -> bool:
        if client.player_id == room.dm_player_id:
            return True
        return bool(token.owner_player_id and token.owner_player_id == client.player_id)

    def _utc_now_iso(self) -> str:
        return datetime.utcnow().isoformat(timespec="seconds") + "Z"

    def _sort_initiatives(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        def _key(entry: dict[str, Any]) -> tuple[Any, ...]:
            return (
                -int(entry.get("initiative_total", 0) or 0),
                -int(entry.get("des_mod", 0) or 0),
                int(entry.get("order_index", 0) or 0),
                str(entry.get("name", "") or ""),
            )

        return sorted(list(entries or []), key=_key)

    async def handle_create_room(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        async with self._lock:
            room_id = room_code()
            while room_id in self.rooms:
                room_id = room_code()
            player_id = payload.get("player_id") or f"dm_{secrets.token_hex(4)}"
            room = RoomState(room_id=room_id, dm_player_id=player_id)
            room.players[player_id] = {
                "player_id": player_id,
                "display_name": payload.get("display_name", "DM"),
                "role": "dm",
                "connected": True,
            }
            self.rooms[room_id] = room
            self.room_clients.setdefault(room_id, set()).add(client)
            client.player_id = player_id
            client.room_id = room_id
            client.role = "dm"
        await client.send({"type": "room_created", "room_id": room_id, "player_id": player_id, "state": room.to_dict()})

    async def handle_join_room(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room_id = str(payload.get("room_id", "")).strip().upper()
        if room_id not in self.rooms:
            await client.send({"type": "error", "message": "Sala no encontrada."})
            return
        room = self.rooms[room_id]
        player_id = payload.get("player_id") or f"pl_{secrets.token_hex(4)}"
        client.player_id = player_id
        client.room_id = room_id
        client.role = payload.get("role", "player")
        room.players[player_id] = {
            "player_id": player_id,
            "display_name": payload.get("display_name", f"Jugador {player_id[-4:]}"),
            "role": client.role,
            "connected": True,
        }
        self.room_clients.setdefault(room_id, set()).add(client)
        await client.send({"type": "room_joined", "room_id": room_id, "player_id": player_id, "state": room.to_dict()})
        await self.broadcast(room_id, {"type": "player_joined", "player": room.players[player_id]}, exclude=client)

    async def handle_load_map(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        room.map_data = dict(payload.get("map_data") or {})
        room.fog.enabled = bool(payload.get("fog_enabled", room.fog.enabled))
        await self.broadcast(client.room_id, {"type": "map_loaded", "map_data": room.map_data, "fog": room.fog.to_dict()})

    async def handle_character_sync(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        snapshot = CharacterSnapshot(
            character_id=str(payload.get("character_id") or f"ch_{secrets.token_hex(4)}"),
            player_id=client.player_id,
            name=str(payload.get("name", "")),
            class_value=str(payload.get("class_value", "")),
            level=int(payload.get("level", 1) or 1),
            attributes=dict(payload.get("attributes") or {}),
            sheet_data=dict(payload.get("sheet_data") or {}),
            image_path=str(payload.get("image_path", "")),
        )
        room.characters[snapshot.character_id] = snapshot
        await self.broadcast(client.room_id, {"type": "character_synced", "character": snapshot.to_dict()})

    async def handle_request_character_load(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        request_id = str(payload.get("request_id") or f"rq_{secrets.token_hex(4)}")
        request_payload = {
            "request_id": request_id,
            "player_id": client.player_id,
            "display_name": str(payload.get("display_name", "")),
            "character_name": str(payload.get("character_name", "")),
            "class_value": str(payload.get("class_value", "")),
            "level": int(payload.get("level", 1) or 1),
            "entry": dict(payload.get("entry") or {}),
        }
        self.pending_character_requests.setdefault(client.room_id, {})[request_id] = request_payload
        dm_client = self._find_dm_client(client.room_id)
        if dm_client is None:
            await client.send({"type": "character_load_rejected", "request_id": request_id, "message": "No hay DM conectado para aprobar la solicitud."})
            return
        await dm_client.send({"type": "character_load_requested", "request": request_payload})

    async def handle_resolve_character_load(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede aprobar personajes."})
            return
        request_id = str(payload.get("request_id", ""))
        decision = str(payload.get("decision", "reject")).strip().lower()
        pending = self.pending_character_requests.get(client.room_id, {})
        request = pending.pop(request_id, None)
        if request is None:
            await client.send({"type": "error", "message": "La solicitud ya no existe."})
            return
        target_client = self._find_client_by_player(client.room_id, str(request.get("player_id", "")))
        if target_client is None:
            return
        if decision == "approve":
            await target_client.send({"type": "character_load_approved", "request_id": request_id, "entry": dict(request.get("entry") or {})})
        else:
            await target_client.send(
                {
                    "type": "character_load_rejected",
                    "request_id": request_id,
                    "message": str(payload.get("message") or "El DM rechazó la carga de personaje."),
                }
            )

    async def handle_upsert_token(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id") or f"tk_{secrets.token_hex(4)}")
        token = room.tokens.get(token_id) or TokenState(token_id=token_id)
        token.owner_player_id = str(payload.get("owner_player_id", token.owner_player_id or client.player_id))
        token.character_id = str(payload.get("character_id", token.character_id))
        token.name = str(payload.get("name", token.name))
        token.class_value = str(payload.get("class_value", token.class_value))
        token.level = int(payload.get("level", token.level or 1))
        token.image_path = str(payload.get("image_path", token.image_path))
        token.x = float(payload.get("x", token.x))
        token.y = float(payload.get("y", token.y))
        token.size_cells = int(payload.get("size_cells", token.size_cells or 1))
        token.vision_cells = int(payload.get("vision_cells", token.vision_cells or 6))
        token.reveals_fog = bool(payload.get("reveals_fog", token.reveals_fog))
        token.combat_attr = str(payload.get("combat_attr", token.combat_attr or ""))
        token.stats = dict(payload.get("stats") or token.stats or {})
        room.tokens[token_id] = token
        await self.broadcast(client.room_id, {"type": "token_upserted", "token": token.to_dict()})

    async def handle_move_token(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", ""))
        token = room.tokens.get(token_id)
        if token is None:
            await client.send({"type": "error", "message": "Token no encontrado."})
            return
        if not self._can_control_token(room, client, token):
            await client.send({"type": "error", "message": "No tienes permiso para mover este token."})
            return
        token.x = float(payload.get("x", token.x))
        token.y = float(payload.get("y", token.y))
        await self.broadcast(client.room_id, {"type": "token_moved", "token_id": token_id, "x": token.x, "y": token.y})

    async def handle_resize_token(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", ""))
        token = room.tokens.get(token_id)
        if token is None:
            await client.send({"type": "error", "message": "Token no encontrado."})
            return
        if not self._can_control_token(room, client, token):
            await client.send({"type": "error", "message": "No tienes permiso para modificar este token."})
            return
        token.size_cells = max(1, int(payload.get("size_cells", token.size_cells)))
        await self.broadcast(client.room_id, {"type": "token_resized", "token_id": token_id, "size_cells": token.size_cells})

    async def handle_remove_token(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", ""))
        token = room.tokens.get(token_id)
        if token is None:
            await client.send({"type": "error", "message": "Token no encontrado."})
            return
        if client.player_id != room.dm_player_id and not self._can_control_token(room, client, token):
            await client.send({"type": "error", "message": "No tienes permiso para quitar este token."})
            return
        room.tokens.pop(token_id, None)
        await self.broadcast(client.room_id, {"type": "token_removed", "token_id": token_id, "character_id": token.character_id})

    async def handle_send_to_graveyard(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", "") or "")
        token = room.tokens.pop(token_id, None)
        if token is None:
            await client.send({"type": "error", "message": "Token no encontrado."})
            return
        grave_entry = token.to_dict()
        grave_entry["downed_at"] = self._utc_now_iso()
        room.graveyard = [entry for entry in list(room.graveyard or []) if str((entry or {}).get("token_id", "")) != token_id]
        room.graveyard.append(grave_entry)
        await self.broadcast(
            client.room_id,
            {
                "type": "token_graveyarded",
                "token_id": token_id,
                "character_id": token.character_id,
                "graveyard": list(room.graveyard or []),
            },
        )

    async def handle_revive_token(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede revivir fichas."})
            return
        token_id = str(payload.get("token_id", "") or "")
        revive_hp = max(1, int(payload.get("hp", 1) or 1))
        match = None
        remaining = []
        for entry in list(room.graveyard or []):
            if str((entry or {}).get("token_id", "")) == token_id and match is None:
                match = dict(entry or {})
            else:
                remaining.append(dict(entry or {}))
        room.graveyard = remaining
        if match is None:
            await client.send({"type": "error", "message": "La ficha no está en el cementerio."})
            return
        stats = dict(match.get("stats") or {})
        stats["HP"] = revive_hp
        match["stats"] = stats
        token = TokenState(
            token_id=str(match.get("token_id", "")),
            owner_player_id=str(match.get("owner_player_id", "")),
            character_id=str(match.get("character_id", "")),
            name=str(match.get("name", "")),
            class_value=str(match.get("class_value", "")),
            level=int(match.get("level", 1) or 1),
            image_path=str(match.get("image_path", "")),
            x=float(match.get("x", 0.0) or 0.0),
            y=float(match.get("y", 0.0) or 0.0),
            size_cells=int(match.get("size_cells", 1) or 1),
            vision_cells=int(match.get("vision_cells", 6) or 6),
            reveals_fog=bool(match.get("reveals_fog", True)),
            combat_attr=str(match.get("combat_attr", "")),
            stats=stats,
        )
        room.tokens[token.token_id] = token
        await self.broadcast(
            client.room_id,
            {
                "type": "token_revived",
                "token": token.to_dict(),
                "graveyard": list(room.graveyard or []),
            },
        )

    async def handle_skill_hit(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", "") or "")
        if not token_id:
            return
        damage = int(payload.get("damage", 0) or 0)
        await self.broadcast(
            client.room_id,
            {
                "type": "skill_hit",
                "token_id": token_id,
                "damage": damage,
                "source_player_id": str(payload.get("source_player_id", client.player_id) or ""),
            },
        )

    async def handle_skill_positive(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", "") or "")
        if not token_id:
            return
        await self.broadcast(
            client.room_id,
            {
                "type": "skill_positive",
                "token_id": token_id,
                "source_player_id": str(payload.get("source_player_id", client.player_id) or ""),
            },
        )

    async def handle_skill_heal(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        token_id = str(payload.get("token_id", "") or "")
        if not token_id:
            return
        heal = int(payload.get("heal", 0) or 0)
        await self.broadcast(
            client.room_id,
            {
                "type": "skill_heal",
                "token_id": token_id,
                "heal": heal,
                "source_player_id": str(payload.get("source_player_id", client.player_id) or ""),
            },
        )

    async def handle_combat_fx(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        fx_type = str(payload.get("fx_type", "") or "").strip()
        actor_id = str(payload.get("actor_id", "") or "").strip()
        if not fx_type or not actor_id:
            return
        await self.broadcast(
            client.room_id,
            {
                "type": "combat_fx",
                "fx_type": fx_type,
                "actor_id": actor_id,
                "target_id": str(payload.get("target_id", "") or ""),
                "card_frame": str(payload.get("card_frame", "") or ""),
                "source_player_id": str(payload.get("source_player_id", client.player_id) or ""),
            },
        )

    async def handle_combat_popup(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        popup_kind = str(payload.get("popup_kind", "") or "").strip()
        if not popup_kind:
            return
        await self.broadcast(
            client.room_id,
            {
                "type": "combat_popup",
                "popup_kind": popup_kind,
                "payload": dict(payload.get("payload") or {}),
                "source_player_id": str(payload.get("source_player_id", client.player_id) or ""),
            },
        )

    async def handle_remove_character(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede quitar personajes."})
            return
        character_id = str(payload.get("character_id", ""))
        snapshot = room.characters.pop(character_id, None)
        if snapshot is None:
            await client.send({"type": "error", "message": "Personaje no encontrado."})
            return
        removed_tokens = []
        for token_id, token in list(room.tokens.items()):
            if str(token.character_id or "") == character_id:
                removed_tokens.append(token_id)
                room.tokens.pop(token_id, None)
        await self.broadcast(
            client.room_id,
            {
                "type": "character_removed",
                "character_id": character_id,
                "player_id": snapshot.player_id,
                "removed_tokens": removed_tokens,
            },
        )

    async def handle_fog_reveal(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        room.fog.enabled = bool(payload.get("enabled", room.fog.enabled))
        room.fog.revealed_cells = list(payload.get("revealed_cells") or room.fog.revealed_cells)
        await self.broadcast(client.room_id, {"type": "fog_updated", "fog": room.fog.to_dict()})

    async def handle_grant_item(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        item = dict(payload.get("item") or {})
        target_player_id = str(payload.get("target_player_id", ""))
        grant_payload = {"type": "item_granted", "target_player_id": target_player_id, "item": item}
        room.forge_items.append({"target_player_id": target_player_id, "item": item})
        await self.broadcast(client.room_id, grant_payload)

    async def handle_add_rule(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede modificar reglas."})
            return
        rule = str(payload.get("rule", "")).strip()
        if not rule:
            return
        room.rules.append(rule)
        await self.broadcast(client.room_id, {"type": "rules_updated", "rules": list(room.rules)})

    async def handle_remove_rule(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede modificar reglas."})
            return
        rule = str(payload.get("rule", "")).strip()
        if rule and rule in room.rules:
            room.rules.remove(rule)
        await self.broadcast(client.room_id, {"type": "rules_updated", "rules": list(room.rules)})

    async def handle_set_rules(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede modificar reglas."})
            return
        rules = [str(r).strip() for r in (payload.get("rules") or []) if str(r).strip()]
        room.rules = list(rules)
        await self.broadcast(client.room_id, {"type": "rules_updated", "rules": list(room.rules)})

    async def handle_start_combat(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede iniciar combate."})
            return
        expected_players = []
        seen = set()
        for player_id in list(payload.get("expected_players") or []):
            pid = str(player_id or "").strip()
            if pid and pid not in seen:
                seen.add(pid)
                expected_players.append(pid)
        room.combat_state = {
            "active": True,
            "round": 1,
            "turn_index": 0,
            "expected_players": expected_players,
            "submitted_players": [],
            "initiatives": [],
            "ready": False,
            "started_at": self._utc_now_iso(),
            "movement_enabled": bool(payload.get("movement_enabled", (room.combat_state or {}).get("movement_enabled", False))),
            "crit_enabled": bool(payload.get("crit_enabled", (room.combat_state or {}).get("crit_enabled", True))),
            "crit_multiplier": max(1, int(payload.get("crit_multiplier", (room.combat_state or {}).get("crit_multiplier", 2)) or 2)),
            "actions_per_turn": max(1, int(payload.get("actions_per_turn", (room.combat_state or {}).get("actions_per_turn", 1)) or 1)),
            "show_ac": bool(payload.get("show_ac", (room.combat_state or {}).get("show_ac", False))),
        }
        await self.broadcast(client.room_id, {"type": "combat_updated", "combat_state": dict(room.combat_state or {})})

    async def handle_end_combat(self, client: ClientConnection, _payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede finalizar combate."})
            return
        room.combat_state = {}
        await self.broadcast(client.room_id, {"type": "combat_updated", "combat_state": {}})

    async def handle_submit_initiatives(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        combat_state = dict(room.combat_state or {})
        if not combat_state.get("active"):
            await client.send({"type": "error", "message": "No hay un combate activo."})
            return
        entries = []
        for raw_entry in list(payload.get("entries") or []):
            entry = dict(raw_entry or {})
            actor_id = str(entry.get("actor_id", "") or "").strip()
            if not actor_id:
                continue
            entry["actor_id"] = actor_id
            entry["player_id"] = client.player_id
            entry["name"] = str(entry.get("name", "") or "Combatiente")
            entry["initiative_roll"] = int(entry.get("initiative_roll", 0) or 0)
            entry["des_mod"] = int(entry.get("des_mod", 0) or 0)
            entry["initiative_total"] = int(entry.get("initiative_total", entry["initiative_roll"] + entry["des_mod"]) or 0)
            entry["order_index"] = int(entry.get("order_index", 0) or 0)
            entries.append(entry)
        initiatives = [entry for entry in list(combat_state.get("initiatives") or []) if str(entry.get("player_id", "")) != client.player_id]
        initiatives.extend(entries)
        combat_state["initiatives"] = initiatives
        submitted_players = [str(pid) for pid in list(combat_state.get("submitted_players") or []) if str(pid)]
        if client.player_id not in submitted_players:
            submitted_players.append(client.player_id)
        combat_state["submitted_players"] = submitted_players
        expected_players = [str(pid) for pid in list(combat_state.get("expected_players") or []) if str(pid)]
        ready = bool(expected_players) and all(pid in submitted_players for pid in expected_players)
        combat_state["ready"] = ready
        if ready:
            combat_state["initiatives"] = self._sort_initiatives(combat_state["initiatives"])
            combat_state["turn_index"] = min(int(combat_state.get("turn_index", 0) or 0), max(0, len(combat_state["initiatives"]) - 1))
        room.combat_state = combat_state
        await self.broadcast(client.room_id, {"type": "combat_updated", "combat_state": dict(room.combat_state or {})})

    async def handle_advance_turn(self, client: ClientConnection, _payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        combat_state = dict(room.combat_state or {})
        if not combat_state.get("active") or not combat_state.get("ready"):
            await client.send({"type": "error", "message": "El combate no está listo para avanzar turno."})
            return
        initiatives = list(combat_state.get("initiatives") or [])
        if not initiatives:
            await client.send({"type": "error", "message": "No hay iniciativas registradas."})
            return
        turn_index = max(0, min(int(combat_state.get("turn_index", 0) or 0), len(initiatives) - 1))
        active_entry = dict(initiatives[turn_index] or {})
        active_player_id = str(active_entry.get("player_id", "") or "")
        if client.player_id != room.dm_player_id and client.player_id != active_player_id:
            await client.send({"type": "error", "message": "Solo el combatiente activo o el DM pueden finalizar este turno."})
            return
        next_index = turn_index + 1
        round_num = max(1, int(combat_state.get("round", 1) or 1))
        if next_index >= len(initiatives):
            next_index = 0
            round_num += 1
        combat_state["turn_index"] = next_index
        combat_state["round"] = round_num
        room.combat_state = combat_state
        await self.broadcast(client.room_id, {"type": "combat_updated", "combat_state": dict(room.combat_state or {})})

    async def handle_set_combat_option(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede cambiar opciones de combate."})
            return
        combat_state = dict(room.combat_state or {})
        option_name = str(payload.get("name", "") or "").strip().lower()
        if option_name == "movement_enabled":
            combat_state["movement_enabled"] = bool(payload.get("value", False))
        elif option_name == "crit_enabled":
            combat_state["crit_enabled"] = bool(payload.get("value", False))
        elif option_name == "crit_multiplier":
            combat_state["crit_multiplier"] = max(1, int(payload.get("value", 2) or 2))
        elif option_name == "actions_per_turn":
            combat_state["actions_per_turn"] = max(1, int(payload.get("value", 1) or 1))
        elif option_name == "show_ac":
            combat_state["show_ac"] = bool(payload.get("value", False))
        room.combat_state = combat_state
        await self.broadcast(client.room_id, {"type": "combat_updated", "combat_state": dict(room.combat_state or {})})

    async def handle_load_combat_state(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede cargar estado de combate."})
            return
        combat_state = dict(payload.get("combat_state") or {})
        room.combat_state = combat_state
        await self.broadcast(client.room_id, {"type": "combat_updated", "combat_state": dict(room.combat_state or {})})

    async def handle_suggest_rule(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        suggestion = str(payload.get("rule", "")).strip()
        if not suggestion:
            return
        entry = {
            "id": str(payload.get("suggestion_id") or f"rs_{secrets.token_hex(4)}"),
            "player_id": client.player_id,
            "player_name": room.players.get(client.player_id, {}).get("display_name", ""),
            "rule": suggestion,
        }
        room.rule_suggestions.append(entry)
        await self.broadcast(client.room_id, {"type": "rule_suggestion_added", "suggestion": entry})

    async def handle_resolve_rule_suggestion(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        if client.player_id != room.dm_player_id:
            await client.send({"type": "error", "message": "Solo el DM puede aprobar reglas."})
            return
        suggestion_id = str(payload.get("suggestion_id", "")).strip()
        decision = str(payload.get("decision", "reject")).strip().lower()
        suggestion = None
        for entry in list(room.rule_suggestions):
            if str(entry.get("id", "")) == suggestion_id:
                suggestion = entry
                room.rule_suggestions.remove(entry)
                break
        if suggestion is None:
            return
        if decision == "approve":
            rule_text = str(suggestion.get("rule", "")).strip()
            if rule_text:
                room.rules.append(rule_text)
        await self.broadcast(
            client.room_id,
            {
                "type": "rule_suggestion_resolved",
                "suggestion_id": suggestion_id,
                "decision": decision,
                "rules": list(room.rules),
            },
        )

    async def handle_get_state(self, client: ClientConnection, _payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room is None:
            return
        await client.send({"type": "state", "state": room.to_dict()})

    async def handle_leave_room(self, client: ClientConnection, _payload: dict[str, Any]) -> None:
        room = self.rooms.get(client.room_id)
        if room and client.player_id in room.players:
            room.players[client.player_id]["connected"] = False
            await self.broadcast(client.room_id, {"type": "player_left", "player_id": client.player_id}, exclude=client)
        self._discard_client(client)

    async def handle_message(self, client: ClientConnection, payload: dict[str, Any]) -> None:
        msg_type = payload.get("type")
        handlers = {
            "create_room": self.handle_create_room,
            "join_room": self.handle_join_room,
            "load_map": self.handle_load_map,
            "character_sync": self.handle_character_sync,
            "request_character_load": self.handle_request_character_load,
            "resolve_character_load": self.handle_resolve_character_load,
            "upsert_token": self.handle_upsert_token,
            "move_token": self.handle_move_token,
            "resize_token": self.handle_resize_token,
            "remove_token": self.handle_remove_token,
            "remove_character": self.handle_remove_character,
            "fog_reveal": self.handle_fog_reveal,
            "grant_item": self.handle_grant_item,
            "get_state": self.handle_get_state,
            "leave_room": self.handle_leave_room,
            "add_rule": self.handle_add_rule,
            "remove_rule": self.handle_remove_rule,
            "suggest_rule": self.handle_suggest_rule,
            "resolve_rule_suggestion": self.handle_resolve_rule_suggestion,
            "set_rules": self.handle_set_rules,
            "start_combat": self.handle_start_combat,
            "end_combat": self.handle_end_combat,
            "submit_initiatives": self.handle_submit_initiatives,
            "advance_turn": self.handle_advance_turn,
            "set_combat_option": self.handle_set_combat_option,
            "load_combat_state": self.handle_load_combat_state,
            "send_to_graveyard": self.handle_send_to_graveyard,
            "revive_token": self.handle_revive_token,
            "skill_hit": self.handle_skill_hit,
            "skill_positive": self.handle_skill_positive,
            "skill_heal": self.handle_skill_heal,
            "combat_fx": self.handle_combat_fx,
            "combat_popup": self.handle_combat_popup,
        }
        handler = handlers.get(msg_type)
        if handler is None:
            await client.send({"type": "error", "message": f"Mensaje no soportado: {msg_type}"})
            return
        try:
            await handler(client, payload)
        except Exception as exc:
            try:
                await client.send({"type": "error", "message": f"Error interno del servidor: {exc}"})
            except Exception:
                pass

    async def client_loop(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        client = ClientConnection(reader=reader, writer=writer)
        try:
            while not reader.at_eof():
                try:
                    raw = await reader.readline()
                except Exception:
                    # Evitar caída silenciosa de sala por líneas/payloads demasiado grandes.
                    try:
                        await client.send({"type": "error", "message": "Mensaje demasiado grande o inválido."})
                    except Exception:
                        pass
                    break
                if not raw:
                    break
                try:
                    payload = json.loads(raw.decode("utf-8").strip())
                except Exception:
                    await client.send({"type": "error", "message": "JSON inválido."})
                    continue
                await self.handle_message(client, payload)
        finally:
            if client.room_id and client.player_id and client.room_id in self.rooms:
                room = self.rooms[client.room_id]
                if client.player_id in room.players:
                    room.players[client.player_id]["connected"] = False
            self._discard_client(client)


async def run_server(host: str, port: int) -> None:
    party_server = PartyServer()
    # Aumentar límite para mensajes grandes (p. ej. mapas importados con muchas celdas).
    # El límite por defecto de StreamReader (~64 KiB) puede cerrar la conexión.
    server = await asyncio.start_server(
        party_server.client_loop,
        host=host,
        port=port,
        limit=8 * 1024 * 1024,
    )
    sockets = ", ".join(str(sock.getsockname()) for sock in (server.sockets or []))
    print(f"Party server listening on {sockets}")
    async with server:
        await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="RollForge party server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    asyncio.run(run_server(args.host, args.port))


if __name__ == "__main__":
    main()
