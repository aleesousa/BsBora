"""Armazenamento em memória das 3 opções de cada sessão.

Serve para o protótipo: os dados somem quando o processo reinicia e não são
compartilhados entre vários workers do uvicorn. Para produção, trocar por Supabase.
"""

from collections import OrderedDict
import threading
import time
import uuid

from .schemas import SessionState


class SessionStore:
    def __init__(self, ttl_seconds: int = 3600, max_sessions: int = 500):
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._data: OrderedDict[str, tuple[float, SessionState]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def new_id() -> str:
        return uuid.uuid4().hex

    def save(self, session_id: str, state: SessionState) -> None:
        with self._lock:
            self._purge()
            self._data[session_id] = (time.monotonic(), state)
            self._data.move_to_end(session_id)
            # Descarta as sessões mais antigas para limitar o uso de memória.
            while len(self._data) > self.max_sessions:
                self._data.popitem(last=False)

    def get(self, session_id: str) -> SessionState | None:
        with self._lock:
            self._purge()
            item = self._data.get(session_id)
            return item[1] if item else None

    def _purge(self) -> None:
        limite = time.monotonic() - self.ttl_seconds
        for key in [k for k, (t, _) in self._data.items() if t < limite]:
            del self._data[key]


# Instância única usada pelo router.
store = SessionStore()
