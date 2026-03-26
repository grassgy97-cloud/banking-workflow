from google import genai
from dotenv import load_dotenv
import os

load_dotenv()

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

resp = client.models.generate_content(
    model=model,
    contents="只回复 OK"
)

print(resp.text)
