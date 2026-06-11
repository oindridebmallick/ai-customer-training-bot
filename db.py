from pymongo import MongoClient
from dotenv import load_dotenv
import os

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")

client = MongoClient(MONGO_URI)

db = client[DB_NAME]

print("MongoDB Connected Successfully!")

personas = db["personas"]

print("\nChoose Difficulty:")
print("Easy")
print("Medium")
print("Hard")
print("Very Hard")

difficulty = input("\nEnter difficulty: ")

selected_personas = personas.find(
    {"difficulty": difficulty}
)

print(f"\n=== {difficulty} PERSONAS ===\n")

found = False

for persona in selected_personas:

    found = True

    print("Name:", persona["persona_name"])
    print("Conversation Style:", persona["conversation_style"])

    print("\nQuestions:")

    for question in persona["sample_questions"]:
        print("-", question)

    print("\n---------------------------\n")

if not found:
    print("No persona found.")