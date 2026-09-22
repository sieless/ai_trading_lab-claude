"""
OpenHuman API Client
====================
Connects to a running OpenHuman desktop app's Rust core via JSON-RPC
to use its Memory Tree, model routing, and agent harness from bridge.py.

Usage:
    client = OpenHumanClient()
    if client.available:
        client.store_memory("conversation", key, value)
        memories = client.search_memory("conversation", query)
"""

import json
import time
import urllib.request
import urllib.error

# OpenHuman core listens on these ports (dev=1865, production varies)
OPENHUMAN_PORTS = [1865, 1870, 1880]
OPENHUMAN_AVAILABLE = False
OPENHUMAN_CLIENT = None


class OpenHumanClient:
    """Client for OpenHuman's JSON-RPC API."""

    def __init__(self, host="127.0.0.1", port=None):
        self.host = host
        self.port = port
        self.base_url = None
        self.available = False
        self.version = None
        self._detect()

    def _detect(self):
        """Auto-detect OpenHuman core on common ports."""
        ports_to_try = [self.port] if self.port else OPENHUMAN_PORTS
        for port in ports_to_try:
            if self._ping(port):
                self.port = port
                self.base_url = f"http://{self.host}:{port}"
                self.available = True
                self.version = self._get_version()
                return True
        return False

    def _ping(self, port):
        """Check if OpenHuman core is listening on a port."""
        try:
            req = urllib.request.Request(f"http://{self.host}:{port}/health",
                                         method="GET")
            resp = urllib.request.urlopen(req, timeout=2)
            return resp.status == 200
        except Exception:
            try:
                req = urllib.request.Request(f"http://{self.host}:{port}/",
                                             method="GET")
                resp = urllib.request.urlopen(req, timeout=2)
                return resp.status < 500
            except Exception:
                return False

    def _get_version(self):
        """Try to get OpenHuman version info."""
        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/version", method="GET")
            resp = urllib.request.urlopen(req, timeout=3)
            data = json.loads(resp.read().decode())
            return data.get("version", "unknown")
        except Exception:
            return "unknown"

    def _rpc_call(self, method, params=None):
        """Make a JSON-RPC call to OpenHuman core."""
        if not self.available:
            return None
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
            "id": int(time.time() * 1000),
        }
        try:
            req = urllib.request.Request(
                f"{self.base_url}/api/rpc",
                data=json.dumps(payload).encode(),
                headers={"content-type": "application/json"},
            )
            resp = urllib.request.urlopen(req, timeout=10)
            result = json.loads(resp.read().decode())
            if "error" in result:
                return None
            return result.get("result")
        except Exception:
            return None

    # ── Memory Tree API ─────────────────────────────────────────────────

    def store_memory(self, namespace, key, content, metadata=None):
        """Store a memory chunk in OpenHuman's Memory Tree."""
        return self._rpc_call("memory_tree.store", {
            "namespace": namespace,
            "key": key,
            "content": content,
            "metadata": metadata or {},
        })

    def search_memory(self, namespace, query, limit=5):
        """Search memory chunks by content."""
        return self._rpc_call("memory_tree.search", {
            "namespace": namespace,
            "query": query,
            "limit": limit,
        })

    def get_memory(self, namespace, key):
        """Retrieve a specific memory chunk."""
        return self._rpc_call("memory_tree.get", {
            "namespace": namespace,
            "key": key,
        })

    def list_memories(self, namespace):
        """List all memory chunks in a namespace."""
        return self._rpc_call("memory_tree.list", {
            "namespace": namespace,
        })

    def delete_memory(self, namespace, key):
        """Delete a memory chunk."""
        return self._rpc_call("memory_tree.delete", {
            "namespace": namespace,
            "key": key,
        })

    # ── Conversation / Session API ──────────────────────────────────────

    def store_conversation_turn(self, session_id, role, content, metadata=None):
        """Store a conversation turn in OpenHuman memory."""
        key = f"turn_{session_id}_{int(time.time() * 1000)}"
        return self.store_memory(
            f"conversation_{session_id}",
            key,
            content,
            metadata={"role": role, ** (metadata or {})},
        )

    def get_conversation_history(self, session_id):
        """Retrieve full conversation history for a session."""
        return self.list_memories(f"conversation_{session_id}")

    # ── Agent / Model Routing API ───────────────────────────────────────

    def list_providers(self):
        """List configured model providers."""
        return self._rpc_call("providers.list")

    def chat(self, model, messages, max_tokens=4096):
        """Send a chat through OpenHuman's model router."""
        return self._rpc_call("chat", {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
        })

    # ── Integration API ─────────────────────────────────────────────────

    def list_integrations(self):
        """List connected OAuth integrations."""
        return self._rpc_call("integrations.list")

    # ── Workspace API ───────────────────────────────────────────────────

    def get_workspace_info(self):
        """Get OpenHuman workspace information."""
        return self._rpc_call("workspace.info")


def get_client():
    """Get or create the global OpenHuman client."""
    global OPENHUMAN_CLIENT, OPENHUMAN_AVAILABLE
    if OPENHUMAN_CLIENT is None:
        OPENHUMAN_CLIENT = OpenHumanClient()
        OPENHUMAN_AVAILABLE = OPENHUMAN_CLIENT.available
    return OPENHUMAN_CLIENT


def check_openhuman():
    """Check if OpenHuman is running and update global state."""
    client = get_client()
    return client.available


def store_conversation(question, response, analysis=None):
    """Store a full QA turn in OpenHuman's memory tree."""
    client = get_client()
    if not client.available:
        return False
    session_id = f"bridge_{int(time.time())}"
    client.store_conversation_turn(session_id, "user", question)
    client.store_conversation_turn(session_id, "fable", response,
                                   {"word_count": len(response.split())})
    if analysis:
        client.store_conversation_turn(session_id, "analysis", analysis)
    return True


if __name__ == "__main__":
    c = OpenHumanClient()
    if c.available:
        print(f"OpenHuman v{c.version} detected at {c.base_url}")
        print(f"Workspace: {c.get_workspace_info()}")
        print(f"Providers: {c.list_providers()}")
    else:
        print("OpenHuman not running")
        print("Start it from the desktop app, then re-run")
