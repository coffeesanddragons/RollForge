from __future__ import annotations

import argparse
import asyncio
import json
import secrets
from dataclasses import dataclass
from typing import Any

from server.session_state import CharacterSnapshot, RoomState, TokenState


def dumps(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")


def room_code() -> str:
    return secrets.token_hex(3).upper()


@dataclass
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
        token.size_cells = max(1, int(payload.get("size_cells", token.size_cells)))
        await self.broadcast(client.room_id, {"type": "token_resized", "token_id": token_id, "size_cells": token.size_cells})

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
            "upsert_token": self.handle_upsert_token,
            "move_token": self.handle_move_token,
            "resize_token": self.handle_resize_token,
            "fog_reveal": self.handle_fog_reveal,
            "grant_item": self.handle_grant_item,
            "get_state": self.handle_get_state,
            "leave_room": self.handle_leave_room,
        }
        handler = handlers.get(msg_type)
        if handler is None:
            await client.send({"type": "error", "message": f"Mensaje no soportado: {msg_type}"})
            return
        await handler(client, payload)

    async def client_loop(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        client = ClientConnection(reader=reader, writer=writer)
        try:
            while not reader.at_eof():
                raw = await reader.readline()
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
    server = await asyncio.start_server(party_server.client_loop, host=host, port=port)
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

