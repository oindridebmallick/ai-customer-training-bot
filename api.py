from fastapi import FastAPI
from pydantic import BaseModel
import ollama
from pymongo import MongoClient
from dotenv import load_dotenv
import os

load_dotenv()

client = MongoClient(
    os.getenv("MONGO_URI")
)

db = client[
    os.getenv("DB_NAME")
]
chat_sessions = db["chat_sessions"]
training_metrics = db["training_metrics"]

app = FastAPI()


class ChatRequest(BaseModel):
    message: str


@app.get("/")
def home():

    return {
        "message":
        "AI Customer Training API Running"
    }


@app.post("/chat")
def chat(request: ChatRequest):

    response = ollama.chat(
        model="qwen2.5:3b",
        messages=[
            {
                "role": "user",
                "content": request.message
            }
        ]
    )

    return {
        "reply":
        response["message"]["content"]
    }
from fastapi.encoders import jsonable_encoder

@app.get("/history")
def history():

    chats = list(
        chat_sessions.find(
            {},
            {"_id": 0}
        )
    )

    return jsonable_encoder(chats)

@app.get("/session/{session_id}")
def get_session(session_id: str):

    chats = list(
        chat_sessions.find(
            {
                "session_id": session_id
            },
            {
                "_id": 0
            }
        )
    )
    return {
        "session_id": session_id,
        "message_count": len(chats),
        "conversation": jsonable_encoder(chats)
    }


@app.get("/dashboard")
def dashboard():

    all_metrics = list(
        training_metrics.find()
    )

    if len(all_metrics) == 0:

        return {
            "message": "No training data found"
        }

    total_sessions = len(all_metrics)

    avg_score = sum(
        m["overall_score"]
        for m in all_metrics
    ) / total_sessions

    best_score = max(
        m["overall_score"]
        for m in all_metrics
    )

    worst_score = min(
        m["overall_score"]
        for m in all_metrics
    )

    return {
        "total_sessions": total_sessions,
        "average_score": round(avg_score, 2),
        "best_score": best_score,
        "worst_score": worst_score
    }