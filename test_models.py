import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"),
                      http_options=types.HttpOptions(timeout=60_000))

for model in ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash",
              "gemini-3.7-flash", "gemini-3.8-flash", "gemini-3.1-flash-lite"]:
    try:
        r = client.models.generate_content(model=model, contents="Réponds juste : OK")
        print(f"OK   {model} -> {(r.text or '').strip()[:30]}")
    except Exception as e:
        print(f"FAIL {model} -> {str(e)[:90]}")