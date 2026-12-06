import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
chat = client.chats.create(model="gemini-3.5-flash-lite")

print("Chat with Gemini. Type 'exit' to quit.")

while True:
    prompt = input("You: ")
    if prompt.lower() == "exit":
        break

    response = chat.send_message(prompt)
    print("Gemini:", response.text)
