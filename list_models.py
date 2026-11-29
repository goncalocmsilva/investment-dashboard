"""Lista os modelos Gemini disponiveis para a TUA chave (os que suportam chat)."""
import os
from dotenv import load_dotenv
load_dotenv()
import google.generativeai as genai

genai.configure(api_key=os.environ["GEMINI_API_KEY"])
print("Modelos disponiveis para gerar texto:")
for m in genai.list_models():
    if "generateContent" in m.supported_generation_methods:
        print(" -", m.name)
