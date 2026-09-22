from google import genai
import os
import sys
# Need to import config to get the key
sys.path.append("c:/Users/Administrator/Desktop/ai_trading_lab-claude")
try:
    from config import GEMINI_API_KEY
    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents='Test connection. Reply with "OK"'
    )
    print(f"SUCCESS: {response.text}")
except Exception as e:
    print(f"API ERROR: {e}")
