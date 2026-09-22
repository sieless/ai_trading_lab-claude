import logging
import json
import os
import threading
from logging.handlers import RotatingFileHandler
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime


class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_entry = {
            "time": datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S"),
            "level": record.levelname,
            "agent": record.name,
            "msg": record.getMessage(),
        }
        return json.dumps(log_entry)


_loggers = {}


def setup_logger(name):
    if name in _loggers:
        return _loggers[name]

    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    os.makedirs("logs", exist_ok=True)
    file_handler = RotatingFileHandler(
        f"logs/{name}.log", maxBytes=10 * 1024 * 1024, backupCount=5
    )
    file_handler.setFormatter(JsonFormatter())
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(stream_handler)

    _loggers[name] = logger
    return logger


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(
            json.dumps({"status": "ok", "agent": self.server.agent_name}).encode()
        )

    def log_message(self, *args):
        pass


_health_servers = {}


def start_health_server(agent_name, port):
    server = HTTPServer(("127.0.0.1", port), HealthHandler)
    server.agent_name = agent_name
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    _health_servers[agent_name] = server
    return server
