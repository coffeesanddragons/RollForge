from __future__ import annotations

import json
import socket
import threading
from typing import Any, Callable


class PartyClient:
    def __init__(
        self,
        host: str,
        port: int,
        on_message: Callable[[dict[str, Any]], None] | None = None,
        on_status: Callable[[str], None] | None = None,
    ) -> None:
        self.host = host
        self.port = int(port)
        self.on_message = on_message
        self.on_status = on_status
        self._socket: socket.socket | None = None
        self._reader_file = None
        self._thread: threading.Thread | None = None
        self._running = False

    def connect(self) -> None:
        if self._running:
            return
        sock = socket.create_connection((self.host, self.port), timeout=5.0)
        sock.settimeout(None)
        self._socket = sock
        self._reader_file = sock.makefile("r", encoding="utf-8", newline="\n")
        self._running = True
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()
        self._emit_status("connected")

    def _reader_loop(self) -> None:
        try:
            while self._running and self._reader_file is not None:
                line = self._reader_file.readline()
                if not line:
                    break
                try:
                    payload = json.loads(line.strip())
                except Exception:
                    self._emit_status("invalid_json")
                    continue
                self._emit_message(payload)
        except Exception:
            self._emit_status("disconnected")
        finally:
            self.close()

    def send(self, payload: dict[str, Any]) -> None:
        if not self._socket:
            raise RuntimeError("PartyClient is not connected.")
        raw = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self._socket.sendall(raw)

    def close(self) -> None:
        if not self._running and self._socket is None:
            return
        self._running = False
        try:
            if self._reader_file is not None:
                self._reader_file.close()
        except Exception:
            pass
        self._reader_file = None
        try:
            if self._socket is not None:
                self._socket.close()
        except Exception:
            pass
        self._socket = None
        self._emit_status("closed")

    def _emit_message(self, payload: dict[str, Any]) -> None:
        if self.on_message:
            self.on_message(payload)

    def _emit_status(self, status: str) -> None:
        if self.on_status:
            self.on_status(status)

