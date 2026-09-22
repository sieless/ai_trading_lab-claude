# ============================================
# NEWS AGENT - V2 (NVIDIA NIM)
# Fetches live news, analyzes with AI,
# falls back to rule-based sentiment
# ============================================

import requests
import json
import time
import os
from datetime import datetime
from filelock import FileLock
from pydantic import BaseModel
from config import NEWS_API_KEY, CHAT_LOG
from ai_client import get_ai_client
from state_manager import heartbeat
from logging_setup import setup_logger, start_health_server

logger = setup_logger("NewsAgent")

class NewsAnalysis(BaseModel):
    impact_level: str
    safe_to_trade: bool
    sentiment_score: int
    sentiment_label: str
    reason: str

def fetch_financial_news():
    if not NEWS_API_KEY or NEWS_API_KEY == "your_news_api_key":
        return []

    url = f"https://newsapi.org/v2/top-headlines?category=business&language=en&apiKey={NEWS_API_KEY}"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if data.get("status") == "ok":
            return [article["title"] for article in data.get("articles", [])[:15]]
    except Exception as e:
        logger.error(f"Error fetching news: {e}")
    return []

def rule_based_sentiment(headlines):
    if not headlines:
        return NewsAnalysis(
            impact_level="LOW",
            safe_to_trade=True,
            sentiment_score=50,
            sentiment_label="NEUTRAL",
            reason="No news data available"
        )

    text = " ".join(headlines).lower()
    bearish_words = ["crash", "decline", "recession", "inflation", "war", "crisis",
                     "drop", "fall", "bear", "loss", "tariff", "sanction"]
    bullish_words = ["growth", "rally", "boom", "profit", "record", "surge",
                     "gain", "bull", "recovery", "expansion", "innovation"]

    bearish_count = sum(1 for w in bearish_words if w in text)
    bullish_count = sum(1 for w in bullish_words if w in text)

    net = bullish_count - bearish_count
    total = bearish_count + bullish_count

    if total == 0:
        return NewsAnalysis(
            impact_level="LOW", safe_to_trade=True,
            sentiment_score=50, sentiment_label="NEUTRAL",
            reason="No market-sensitive keywords detected"
        )

    score = 50 + net * 5
    score = max(0, min(100, score))

    if score > 65:
        label = "BULLISH"
    elif score < 35:
        label = "BEARISH"
    else:
        label = "NEUTRAL"

    impact = "LOW"
    if abs(net) >= 3:
        impact = "MEDIUM"
    if abs(net) >= 5:
        impact = "HIGH"

    safe = impact not in ["HIGH", "EXTREME"]

    return NewsAnalysis(
        impact_level=impact, safe_to_trade=safe,
        sentiment_score=score, sentiment_label=label,
        reason=f"Rule-based: {bullish_count} bullish / {bearish_count} bearish signals"
    )

def analyze_news_with_ai(headlines):
    if not headlines:
        return rule_based_sentiment(headlines)

    headlines_text = "\n".join([f"- {h}" for h in headlines])

    prompt = f"""You are a top-tier macroeconomic quantitative analyst.
Analyze the following current financial headlines:

{headlines_text}

Task: Determine the overall market sentiment for Forex and Crypto markets.
1. impact_level: Is there major market-moving news? (LOW, MEDIUM, HIGH, EXTREME)
2. safe_to_trade: Set to False ONLY if impact is HIGH or EXTREME (e.g., rate decisions, wars).
3. sentiment_score: 0 to 100. (0 = panic/crash, 50 = normal, 100 = massive euphoria/bull run).
4. sentiment_label: BEARISH, NEUTRAL, or BULLISH based on the score.
5. reason: A concise 1-sentence summary of why you chose this score.

Output strictly in the requested JSON format."""

    ai_client = get_ai_client()
    result = ai_client.generate_structured(
        prompt=prompt,
        schema=NewsAnalysis,
        temperature=0.1,
        max_tokens=256
    )

    if result is not None:
        return result

    logger.warning("AI unavailable - using rule-based sentiment")
    return rule_based_sentiment(headlines)

def save_news_data(analysis, headlines):
    data = {
        "impact": {
            "overall_impact": analysis.impact_level,
            "safe_to_trade": analysis.safe_to_trade,
            "reason": analysis.reason
        },
        "sentiment": {
            "sentiment": analysis.sentiment_label,
            "score": analysis.sentiment_score
        },
        "headlines": [{"title": h} for h in headlines[:5]],
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    try:
        with FileLock("news_data.json.lock", timeout=5):
            with open("news_data.json", "w") as f:
                json.dump(data, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving news data: {e}")

def post_to_chat(message):
    try:
        with FileLock(f"{CHAT_LOG}.lock", timeout=5):
            try:
                with open(CHAT_LOG, "r") as f: chat = json.load(f)
            except: chat = []
            chat.append({
                "agent": "NewsAgent", "message": message,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            with open(CHAT_LOG, "w") as f: json.dump(chat[-50:], f, indent=2)
    except: pass

def run():
    logger.info("NewsAgent started")
    start_health_server("NewsAgent", 8086)

    _last_hb = 0
    _last_fetch = 0
    FETCH_INTERVAL = 3600  # 1 hour between news updates

    while True:
        try:
            now = time.time()
            if now - _last_hb >= 30:
                heartbeat("NewsAgent", pid=os.getpid())
                _last_hb = now

            if now - _last_fetch >= FETCH_INTERVAL:
                logger.info(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching global headlines...")
                headlines = fetch_financial_news()

                if headlines:
                    logger.info(f"  Fetched {len(headlines)} headlines. Analyzing with AI...")
                else:
                    logger.info(f"  No headlines from API. Using fallback.")

                analysis = analyze_news_with_ai(headlines)
                save_news_data(analysis, headlines)

                logger.info(f"  Impact:    {analysis.impact_level} (Safe: {analysis.safe_to_trade})")
                logger.info(f"  Sentiment: {analysis.sentiment_label} ({analysis.sentiment_score}/100)")
                logger.info(f"  Reason:    {analysis.reason}")

                post_to_chat(
                    f"Macro Sentiment: {analysis.sentiment_label} ({analysis.sentiment_score}/100). "
                    f"Impact: {analysis.impact_level}. {analysis.reason}"
                )
                _last_fetch = now

            time.sleep(10)

        except KeyboardInterrupt:
            break
        except Exception as e:
            logger.error(f"Error in News Agent: {e}")
            post_to_chat(f"NEWS ERROR: {e}")
            time.sleep(10)

if __name__ == "__main__":
    run()
