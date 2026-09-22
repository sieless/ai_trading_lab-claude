# ============================================
# BASE AGENT — RAM Heartbeat + Config Hot-Reload
# All agents should inherit from this
# ============================================

import os
import time
import atexit
from pathlib import Path
from state_manager import heartbeat, HEARTBEAT_RAM_DIR
from config_service import get_config_service, register_config_callback


class BaseAgent:
    """Base class for all trading agents with automatic RAM heartbeat and config hot-reload."""

    def __init__(self, name: str, hb_interval: int = 2):
        self.name = name
        self._hb_interval = hb_interval
        self._last_hb = 0
        self._config_cache = {}
        self._config_callbacks_registered = False
        # Register cleanup on exit
        atexit.register(self._cleanup_heartbeat)

    def _update_heartbeat(self):
        """Call this in your main loop to send heartbeat every N seconds."""
        now = time.time()
        if now - self._last_hb >= self._hb_interval:
            heartbeat(self.name, pid=os.getpid())
            self._last_hb = now

    def _register_config_callbacks(self):
        """Register config hot-reload callbacks for tunable parameters."""
        if self._config_callbacks_registered:
            return
        
        # Override this method in subclasses to register config callbacks
        # Example:
        # register_config_callback("ws_timeout", lambda k, v, o: setattr(self, '_ws_timeout', v))
        
        self._config_callbacks_registered = True

    def get_config(self, key: str, default: Any = None) -> Any:
        """Get a config value with optional default. Uses hot-reloadable config."""
        if not self._config_callbacks_registered:
            self._register_config_callbacks()
        return get_config_service().get(key, default)

    def _cleanup_heartbeat(self):
        """Remove RAM heartbeat file on exit."""
        ram_path = Path(HEARTBEAT_RAM_DIR) / f"heartbeat_{self.name}.tmp"
        if ram_path.exists():
            try:
                ram_path.unlink()
            except Exception:
                pass


def make_agent(name: str, hb_interval: int = 2):
    """Factory to create a BaseAgent without class inheritance."""
    return BaseAgent(name, hb_interval)