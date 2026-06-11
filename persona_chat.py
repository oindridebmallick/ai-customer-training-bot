from pymongo import MongoClient
from dotenv import load_dotenv
import ollama
import os

load_dotenv()

# MongoDB Connection
client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("DB_NAME")]

personas = db["personas"]

# Select a Persona
persona = personas.find_one(
    {"difficulty": "Hard"}
)

# Build Prompt from MongoDB Data
system_prompt = f"""
You are {persona['persona_name']}.

Customer Type:
{persona['customer_type']}

Conversation Style:
{persona['conversation_style']}

Personality Traits:
{', '.join(persona['personality_traits'])}

Common Objections:
{', '.join(persona['common_objections'])}

Rules:

- Act like a real customer.
- Stay in character.
- Ask challenging questions.
- Never reveal you are an AI.
- Never break roleplay.
- Respond naturally.
"""

print("\nAI Customer Ready!\n")
print(f"Persona Loaded: {persona['persona_name']}")
print("\nType 'exit' to quit.\n")

while True:

    user_input = input("You: ")

    if user_input.lower() == "exit":
        break

    response = ollama.chat(
        model="qwen2.5:3b",
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_input
            }
        ]
    )

    print("\nCustomer:")
    print(response["message"]["content"])
    print()