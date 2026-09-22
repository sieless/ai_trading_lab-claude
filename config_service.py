# ============================================
# CONFIG SERVICE — Hot-Reloadable Configuration
# Allows runtime config changes without agent restarts
# ============================================

import json
import time
import threading
import os
from pathlib import Path
from typing import Any, Dict, Optional, Callable
from filelock import FileLock

CONFIG_FILE = "config_runtime.json"
CONFIG_LOCK_FILE = "config_runtime.json.lock"
DEFAULT_CACHE_TTL = 5.0  # seconds

class ConfigService:
    """Thread-safe config service with hot-reload support."""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._config: Dict[str, Any] = {}
        self._callbacks: Dict[str, list] = {}
        self._last_modified = 0
        self._cache_ttl = DEFAULT_CACHE_TTL
        self._running = False
        self._thread = None
        
        self._load()
        self._initialized = True
    
    def _load(self):
        """Load config from file."""
        try:
            with FileLock(CONFIG_LOCK_FILE, timeout=2):
                if os.path.exists(CONFIG_FILE):
                    with open(CONFIG_FILE, 'r') as f:
                        data = json.load(f)
                        self._config = data.get('config', {})
                        self._last_modified = os.path.getmtime(CONFIG_FILE)
        except Exception as e:
            pass  # Use empty config on error
    
    def _watch_loop(self):
        """Background thread to watch for config changes."""
        while self._running:
            time.sleep(1)
            try:
                if os.path.exists(CONFIG_FILE):
                    mtime = os.path.getmtime(CONFIG_FILE)
                    if mtime > self._last_modified:
                        old_config = self._config.copy()
                        self._load()
                        # Notify callbacks of changes
                        self._notify_changes(old_config, self._config)
            except Exception:
                pass
    
    def _notify_changes(self, old: Dict, new: Dict):
        """Notify registered callbacks of config changes."""
        all_keys = set(old.keys()) | set(new.keys())
        for key in all_keys:
            old_val = old.get(key)
            new_val = new.get(key)
            if old_val != new_val and key in self._callbacks:
                for callback in self._callbacks[key]:
                    try:
                        callback(key, new_val, old_val)
                    except Exception:
                        pass
    
    def start_watcher(self):
        """Start the background config watcher thread."""
        if not self._running:
            self._running = True
            self._thread = threading.Thread(target=self._watch_loop, daemon=True)
            self._thread.start()
    
    def stop_watcher(self):
        """Stop the background config watcher thread."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get config value with optional default."""
        # Check if file was modified
        try:
            if os.path.exists(CONFIG_FILE):
                mtime = os.path.getmtime(CONFIG_FILE)
                if mtime > self._last_modified:
                    self._load()
        except Exception:
            pass
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any, reason: str = "") -> bool:
        """Set config value and persist to file."""
        try:
            with FileLock(CONFIG_LOCK_FILE, timeout=3):
                old_val = self._config.get(key)
                self._config[key] = value
                data = {'config': self._config, 'updated_at': time.time(), 'updated_by': 'config_service'}
                with open(CONFIG_FILE, 'w') as f:
                    json.dump(data, f, indent=2)
                self._last_modified = os.path.getmtime(CONFIG_FILE)
                # Notify immediately
                if old_val != value and key in self._callbacks:
                    for callback in self._callbacks[key]:
                        try:
                            callback(key, value, old_val)
                        except Exception:
                            pass
                return True
        except Exception:
            return False
    
    def register_callback(self, key: str, callback: Callable[[str, Any, Any], None]):
        """Register a callback for when a config key changes."""
        if key not in self._callbacks:
            self._callbacks[key] = []
        self._callbacks[key].append(callback)
    
    def unregister_callback(self, key: str, callback: Callable):
        """Unregister a callback."""
        if key in self._callbacks and callback in self._callbacks[key]:
            self._callbacks[key].remove(callback)
    
    def get_all(self) -> Dict[str, Any]:
        """Get all config values."""
        return self._config.copy()
    
    def update_multiple(self, updates: Dict[str, Any], reason: str = "") -> bool:
        """Update multiple config values atomically."""
        try:
            with FileLock(CONFIG_LOCK_FILE, timeout=3):
                old_vals = {k: self._config.get(k) for k in updates}
                self._config.update(updates)
                data = {'config': self._config, 'updated_at': time.time(), 'updated_by': 'config_service'}
                with open(CONFIG_FILE, 'w') as f:
                    json.dump(data, f, indent=2)
                self._last_modified = os.path.getmtime(CONFIG_FILE)
                # Notify callbacks
                for key, new_val in updates.items():
                    old_val = old_vals.get(key)
                    if old_val != new_val and key in self._callbacks:
                        for callback in self._callbacks[key]:
                            try:
                                callback(key, new_val, old_val)
                            except Exception:
                                pass
                return True
        except Exception:
            return False


# Convenience functions for easy use in agents
_config_service = None

def get_config_service() -> ConfigService:
    """Get the singleton ConfigService instance."""
    global _config_service
    if _config_service is None:
        _config_service = ConfigService()
    return _config_service

def get_config(key: str, default: Any = None) -> Any:
    """Get a config value (convenience function)."""
    return get_config_service().get(key, default)

def set_config(key: str, value: Any, reason: str = "") -> bool:
    """Set a config value (convenience function)."""
    return get_config_service().set(key, value, reason)

def register_config_callback(key: str, callback: Callable[[str, Any, Any], None]):
    """Register a callback for config changes (convenience function)."""
    get_config_service().register_callback(key, callback)

def start_config_watcher():
    """Start the config file watcher."""
    get_config_service().start_watcher()


if __name__ == "__main__":
    # Test the config service
    svc = get_config_service()
    svc.set("test_key", "test_value")
    print(f"Get: {svc.get('test_key')}")
    
    def callback(key, new, old):
        print(f"Config changed: {key} = {new} (was {old})")
    
    svc.register_callback("test_key", callback)
    svc.set("test_key", "new_value")
    time.sleep(1)
    print("Test complete")