import json
import time
from datetime import datetime
from typing import Optional
from logging_setup import setup_logger

logger = setup_logger("KnowledgeBase")

_chroma_available = False
_collection = None
_client = None

try:
    import chromadb
    _chroma_available = True
except ImportError:
    logger.warning("chromadb not installed — knowledge base disabled. Run: pip install chromadb")


def _get_client():
    global _client
    if not _chroma_available:
        return None
    if _client is None:
        _client = chromadb.PersistentClient(path="chroma_db")
    return _client


def _get_collection(name: str):
    global _collection
    client = _get_client()
    if client is None:
        return None
    try:
        return client.get_collection(name)
    except:
        return client.create_collection(name)


def store_trade(trade_info: dict):
    coll = _get_collection("trade_history")
    if coll is None:
        return
    try:
        trade_id = str(trade_info.get("order_id", int(time.time() * 1000)))
        metadata = {
            "symbol": trade_info.get("symbol", ""),
            "direction": trade_info.get("direction", ""),
            "profit": str(trade_info.get("profit", 0)),
            "time": trade_info.get("time", datetime.now().isoformat()),
        }
        doc = json.dumps(trade_info)
        coll.upsert(ids=[trade_id], documents=[doc], metadatas=[metadata])
    except Exception as e:
        logger.error(f"store_trade error: {e}")


def find_similar_trades(symbol: str, direction: str = "", n: int = 5) -> list:
    coll = _get_collection("trade_history")
    if coll is None:
        return []
    try:
        if direction:
            where = {"$and": [{"symbol": {"$eq": symbol}}, {"direction": {"$eq": direction}}]}
        else:
            where = {"symbol": {"$eq": symbol}}
        results = coll.query(query_texts=[f"{symbol} {direction}"], n_results=n, where=where)
        docs = results.get("documents", [[]])[0] if results.get("documents") else []
        return [json.loads(d) for d in docs if d]
    except Exception as e:
        logger.error(f"find_similar error: {e}")
        return []


def store_strategy(name: str, params: dict, performance: dict):
    coll = _get_collection("strategies")
    if coll is None:
        return
    try:
        doc = json.dumps({"name": name, "params": params, "performance": performance})
        metadata = {"name": name, "updated": datetime.now().isoformat()}
        coll.upsert(ids=[name], documents=[doc], metadatas=[metadata])
    except Exception as e:
        logger.error(f"store_strategy error: {e}")


def get_top_strategies(n: int = 3) -> list:
    coll = _get_collection("strategies")
    if coll is None:
        return []
    try:
        results = coll.query(query_texts=["top performing strategy"], n_results=n)
        docs = results.get("documents", [[]])[0] if results.get("documents") else []
        return [json.loads(d) for d in docs if d]
    except Exception as e:
        logger.error(f"get_top_strategies error: {e}")
        return []


def store_market_pattern(pattern: str, summary: dict):
    coll = _get_collection("market_patterns")
    if coll is None:
        return
    try:
        pattern_id = str(int(time.time() * 1000))
        metadata = {
            "symbol": summary.get("symbol", ""),
            "pattern": pattern,
            "time": datetime.now().isoformat(),
        }
        coll.add(ids=[pattern_id], documents=[json.dumps(summary)], metadatas=[metadata])
    except Exception as e:
        logger.error(f"store_market_pattern error: {e}")


def is_available() -> bool:
    return _chroma_available
