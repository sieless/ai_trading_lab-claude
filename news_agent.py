# ============================================
# NEWS AGENT - PHASE 3 (LLM RAG)
# Fetches live news and uses Gemini AI to
# analytically determine sentiment and impact.
# ============================================

import requests
import json
import time
from datetime import datetime
from filelock import FileLock
from google import genai
from pydantic import BaseModel
from config import NEWS_API_KEY, GEMINI_API_KEY, CHAT_LOG

# Initialize Gemini Client for News Analysis
client = genai.Client(api_key=GEMINI_API_KEY)

class NewsAnalysis(BaseModel):
    impact_level: str          # "LOW", "MEDIUM", "HIGH", "EXTREME"
    safe_to_trade: bool        # False if impact is HIGH or EXTREME
    sentiment_score: int       # 0 (Extreme Bearish) to 100 (Extreme Bullish)
    sentiment_label: str       # "BEARISH", "NEUTRAL", "BULLISH"
    reason: str                # One sentence summarizing the market mood

def fetch_financial_news():
    """Fetches top financial headlines using NewsAPI."""
    if not NEWS_API_KEY or NEWS_API_KEY == "your_news_api_key":
        return []
    
    url = f"https://newsapi.org/v2/top-headlines?category=business&language=en&apiKey={NEWS_API_KEY}"
    try:
        response = requests.get(url, timeout=10)
        data = response.json()
        if data.get("status") == "ok":
            return [article["title"] for article in data.get("articles", [])[:15]]
    except Exception as e:
        print(f"Error fetching news: {e}")
    return []

def analyze_news_with_llm(headlines):
    """Passes headlines to Gemini for RAG sentiment analysis."""
    if not headlines:
        return NewsAnalysis(
            impact_level="LOW", 
            safe_to_trade=True, 
            sentiment_score=50, 
            sentiment_label="NEUTRAL", 
            reason="No recent news data available."
        )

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

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_schema": NewsAnalysis,
            },
        )
        return NewsAnalysis.model_validate_json(response.text)
    except Exception as e:
        print(f"LLM News Analysis Error: {e}")
        return NewsAnalysis(
            impact_level="UNKNOWN", safe_to_trade=True, 
            sentiment_score=50, sentiment_label="NEUTRAL", 
            reason="Failed to analyze news via AI."
        )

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
        print(f"Error saving news data: {e}")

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
    print("=" * 55)
    print("NEWS AGENT - PHASE 3 (LLM RAG ACTIVE)")
    print("AI-Driven Macro Sentiment Analysis")
    print("=" * 55)
    
    while True:
        try:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching global headlines...")
            headlines = fetch_financial_news()
            
            if headlines:
                print(f"  Fetched {len(headlines)} headlines. Analyzing with Gemini...")
                analysis = analyze_news_with_llm(headlines)
                
                save_news_data(analysis, headlines)
                
                print(f"  Impact:    {analysis.impact_level} (Safe: {analysis.safe_to_trade})")
                print(f"  Sentiment: {analysis.sentiment_label} ({analysis.sentiment_score}/100)")
                print(f"  Reason:    {analysis.reason}\n")
                
                post_to_chat(f"Macro Sentiment: {analysis.sentiment_label} ({analysis.sentiment_score}/100). Impact: {analysis.impact_level}. {analysis.reason}")
            else:
                print(f"  No headlines fetched. API Key missing or exhausted.")
            
            time.sleep(3600) # Check news once per hour
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"News Agent Error: {e}")
            time.sleep(60)

if __name__ == "__main__":
    run()