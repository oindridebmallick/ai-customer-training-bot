import asyncio
import re
import os
import uuid
import tempfile
from datetime import datetime

import edge_tts
import ollama
from bson import ObjectId
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from pymongo import MongoClient
from typing import List, Optional

load_dotenv()

# ── MongoDB ────────────────────────────────────────────────────────────────────
client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("DB_NAME")]

chat_sessions    = db["chat_sessions"]
evaluations      = db["evaluations"]
training_metrics = db["training_metrics"]
personas_col     = db["personas"]
scenarios_col    = db["scenarios"]

# ── Product Knowledge ──────────────────────────────────────────────────────────
with open("knowledge/product.txt", "r", encoding="utf-8") as f:
    product_info = f.read()

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(title="AI Sales Role-play API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Helpers ────────────────────────────────────────────────────────────────────
def serialize(doc):
    """Convert MongoDB document to JSON-safe dict."""
    if doc is None:
        return None
    doc["_id"] = str(doc["_id"])
    return doc

def extract_scores(text: str) -> dict:
    def grab(pattern):
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            v = int(m.group(1))
            return v * 10 if v <= 10 else v
        return 0

    return {
        "overall":       grab(r"OVERALL_SCORE:\s*(\d+)"),
        "communication": grab(r"COMMUNICATION_SCORE:\s*(\d+)"),
        "confidence":    grab(r"CONFIDENCE_SCORE:\s*(\d+)"),
        "objection":     grab(r"OBJECTION_SCORE:\s*(\d+)"),
    }

async def tts_to_file(text: str, path: str):
    communicate = edge_tts.Communicate(text, voice="en-US-AriaNeural")
    await communicate.save(path)

# ══════════════════════════════════════════════════════════════════════════════
# HEALTH
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/")
def home():
    return {"message": "AI Sales Role-play API Running"}


# ══════════════════════════════════════════════════════════════════════════════
# SCENARIOS  (MongoDB collection: scenarios)
# ══════════════════════════════════════════════════════════════════════════════
class PersonaPayload(BaseModel):
    name: str
    role: str = ""
    company: str = ""
    personality: str = ""
    objections: str = ""
    avatar_color: str = "#6366f1"

class ScenarioPayload(BaseModel):
    title: str
    description: str
    difficulty: str = "intermediate"        # beginner | intermediate | advanced
    duration_minutes: int = 15
    category: str = "Discovery"
    skills: List[str] = []
    personas: List[PersonaPayload] = []

@app.get("/scenarios")
def list_scenarios():
    docs = list(scenarios_col.find().sort("created_at", -1))
    result = []
    for d in docs:
        # Attach avg score from training_metrics
        sid = str(d["_id"])
        metrics = list(training_metrics.find({"scenario_id": sid}))
        avg = round(sum(m["overall_score"] for m in metrics) / len(metrics), 1) if metrics else 0
        completed = len(set(m["session_id"] for m in metrics))
        d = serialize(d)
        d["avg_score"] = avg
        d["completed"] = completed
        result.append(d)
    return result

@app.post("/scenarios", status_code=201)
def create_scenario(payload: ScenarioPayload):
    doc = payload.dict()
    doc["created_at"] = datetime.utcnow()
    doc["updated_at"] = datetime.utcnow()
    result = scenarios_col.insert_one(doc)
    doc["_id"] = str(result.inserted_id)
    return doc

@app.put("/scenarios/{scenario_id}")
def update_scenario(scenario_id: str, payload: ScenarioPayload):
    try:
        oid = ObjectId(scenario_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid scenario ID")
    update = payload.dict()
    update["updated_at"] = datetime.utcnow()
    res = scenarios_col.update_one({"_id": oid}, {"$set": update})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Scenario not found")
    return {"message": "Updated", "id": scenario_id}

@app.delete("/scenarios/{scenario_id}")
def delete_scenario(scenario_id: str):
    try:
        oid = ObjectId(scenario_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid scenario ID")
    res = scenarios_col.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Scenario not found")
    return {"message": "Deleted"}


# ══════════════════════════════════════════════════════════════════════════════
# SESSION  (start → message loop → end)
# ══════════════════════════════════════════════════════════════════════════════
class StartSessionPayload(BaseModel):
    scenario_id: str
    persona_index: int = 0              # which persona in the scenario to use

class MessagePayload(BaseModel):
    text: str

@app.post("/session/start")
def start_session(payload: StartSessionPayload):
    try:
        oid = ObjectId(payload.scenario_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid scenario ID")
    scenario = scenarios_col.find_one({"_id": oid})
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    personas = scenario.get("personas", [])
    persona = personas[payload.persona_index] if personas else {
        "name": "Alex",
        "role": "Prospect",
        "company": "Acme Corp",
        "personality": "curious but skeptical",
        "objections": "price, timeline",
    }

    session_id = str(uuid.uuid4())[:8]
    chat_sessions.insert_one({
        "session_id": session_id,
        "scenario_id": payload.scenario_id,
        "persona": persona,
        "started_at": datetime.utcnow(),
        "speaker": "system",
        "message": f"Session started with persona {persona.get('name','?')}",
    })
    return {
        "session_id": session_id,
        "scenario": {
            "title": scenario.get("title"),
            "difficulty": scenario.get("difficulty"),
            "duration_minutes": scenario.get("duration_minutes", 15),
        },
        "persona": persona,
    }

@app.post("/session/{session_id}/message")
async def session_message(session_id: str, payload: MessagePayload):
    # Fetch context
    history_docs = list(chat_sessions.find({"session_id": session_id}).sort("timestamp", 1))
    scenario_id = next((d.get("scenario_id") for d in history_docs if d.get("scenario_id")), None)

    persona = next((d.get("persona") for d in history_docs if d.get("persona") and d.get("speaker") == "system"), {})
    scenario = scenarios_col.find_one({"_id": ObjectId(scenario_id)}) if scenario_id else {}

    system_prompt = f"""
Product Knowledge:
{product_info}

You are {persona.get('name', 'Alex')}, a {persona.get('role', 'Prospect')} at {persona.get('company', 'a company')}.
Personality: {persona.get('personality', 'professional')}
Common Objections: {persona.get('objections', 'price, timeline')}
Scenario context: {scenario.get('description', '') if scenario else ''}

IMPORTANT RULES:
- You ARE the customer. The user is the salesperson.
- Never break character. Never admit you are AI.
- Respond naturally and concisely (1-3 sentences).
- Raise realistic objections from your persona's list when appropriate.
- Use the product knowledge to ask relevant questions.
"""

    messages = [{"role": "system", "content": system_prompt}]
    for d in history_docs:
        if d.get("speaker") == "user":
            messages.append({"role": "user", "content": d["message"]})
        elif d.get("speaker") == "customer":
            messages.append({"role": "assistant", "content": d["message"]})

    messages.append({"role": "user", "content": payload.text})

    # Save user message
    chat_sessions.insert_one({
        "session_id": session_id,
        "scenario_id": scenario_id,
        "timestamp": datetime.utcnow(),
        "speaker": "user",
        "message": payload.text,
    })

    # LLM reply
    response = ollama.chat(model="qwen2.5:3b", messages=messages)
    ai_reply = response["message"]["content"]

    # Save customer message
    chat_sessions.insert_one({
        "session_id": session_id,
        "scenario_id": scenario_id,
        "timestamp": datetime.utcnow(),
        "speaker": "customer",
        "message": ai_reply,
    })

    # TTS
    audio_path = f"tts_{session_id}.mp3"
    await tts_to_file(ai_reply, audio_path)

    return {
        "reply": ai_reply,
        "audio_url": f"/session/{session_id}/audio",
    }

@app.get("/session/{session_id}/audio")
def get_audio(session_id: str):
    path = f"tts_{session_id}.mp3"
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Audio not found")
    return FileResponse(path, media_type="audio/mpeg")

@app.post("/session/{session_id}/end")
def end_session(session_id: str):
    messages = list(chat_sessions.find({"session_id": session_id}).sort("timestamp", 1))
    scenario_id = next((d.get("scenario_id") for d in messages if d.get("scenario_id")), None)

    transcript = ""
    for m in messages:
        if m.get("speaker") in ("user", "customer"):
            label = "Salesperson" if m["speaker"] == "user" else "Customer"
            transcript += f"{label}: {m['message']}\n"

    if not transcript.strip():
        return {"message": "No conversation to evaluate", "scores": {}}

    eval_prompt = f"""You are an expert sales trainer.
Evaluate this sales conversation strictly using 0-100 scores.

Conversation:
{transcript}

Return EXACTLY in this format (no other text before the scores):
OVERALL_SCORE: <number>
COMMUNICATION_SCORE: <number>
CONFIDENCE_SCORE: <number>
OBJECTION_SCORE: <number>

STRENGTHS:
- point 1
- point 2

WEAKNESSES:
- point 1
- point 2

RECOMMENDATIONS:
- point 1
- point 2
"""

    eval_response = ollama.chat(
        model="qwen2.5:3b",
        messages=[{"role": "user", "content": eval_prompt}]
    )
    eval_text = eval_response["message"]["content"]
    scores = extract_scores(eval_text)

    persona_doc = next((d.get("persona") for d in messages if d.get("persona")), {})
    persona_name = persona_doc.get("name", "Unknown") if isinstance(persona_doc, dict) else "Unknown"

    evaluations.insert_one({
        "session_id": session_id,
        "scenario_id": scenario_id,
        "persona": persona_name,
        "generated_at": datetime.utcnow(),
        "evaluation": eval_text,
        "scores": scores,
    })

    training_metrics.insert_one({
        "session_id": session_id,
        "scenario_id": scenario_id,
        "persona": persona_name,
        "overall_score":       scores["overall"],
        "communication_score": scores["communication"],
        "confidence_score":    scores["confidence"],
        "objection_score":     scores["objection"],
        "created_at": datetime.utcnow(),
    })

    return {
        "session_id": session_id,
        "scores": scores,
        "evaluation": eval_text,
    }

@app.get("/session/{session_id}/transcript")
def get_transcript(session_id: str):
    docs = list(chat_sessions.find({"session_id": session_id}, {"_id": 0}).sort("timestamp", 1))
    return jsonable_encoder(docs)


# ══════════════════════════════════════════════════════════════════════════════
# ANALYTICS
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/dashboard/stats")
def dashboard_stats():
    all_metrics = list(training_metrics.find())
    if not all_metrics:
        return {
            "total_sessions": 0,
            "avg_score": 0,
            "practice_minutes": 0,
            "improvement_pct": 0,
        }

    total = len(all_metrics)
    avg = round(sum(m["overall_score"] for m in all_metrics) / total, 1)

    # Estimate practice time: each session ~15 min average
    sessions = list(chat_sessions.distinct("session_id"))
    practice_minutes = len(sessions) * 15

    # Improvement: compare first half vs second half avg
    half = max(total // 2, 1)
    first_avg = sum(m["overall_score"] for m in all_metrics[:half]) / half
    second_avg = sum(m["overall_score"] for m in all_metrics[half:]) / max(total - half, 1)
    raw_improvement = ((second_avg - first_avg) / max(first_avg, 1)) * 100
    improvement = round(abs(raw_improvement), 1) * (1 if raw_improvement >= 0 else -1)

    return {
        "total_sessions": total,
        "avg_score": avg,
        "practice_minutes": practice_minutes,
        "improvement_pct": improvement,
    }

@app.get("/leaderboard")
def leaderboard():
    top = list(
        training_metrics.find({}, {"_id": 0})
        .sort("overall_score", -1)
        .limit(10)
    )
    # rank them
    for i, item in enumerate(top):
        item["rank"] = i + 1
    return jsonable_encoder(top)

@app.get("/weakest-skills")
def weakest_skills():
    all_metrics = list(training_metrics.find())
    if not all_metrics:
        return []
    total = len(all_metrics)
    skills = {
        "Communication": round(sum(m.get("communication_score", 0) for m in all_metrics) / total, 1),
        "Confidence":    round(sum(m.get("confidence_score", 0) for m in all_metrics) / total, 1),
        "Objection Handling": round(sum(m.get("objection_score", 0) for m in all_metrics) / total, 1),
        "Overall":       round(sum(m.get("overall_score", 0) for m in all_metrics) / total, 1),
    }
    sorted_skills = sorted(skills.items(), key=lambda x: x[1])
    return [{"skill": k, "avg_score": v} for k, v in sorted_skills]

@app.get("/persona-analytics")
def persona_analytics():
    all_metrics = list(training_metrics.find())
    by_persona = {}
    for m in all_metrics:
        p = m.get("persona", "Unknown")
        if p not in by_persona:
            by_persona[p] = {"scores": [], "sessions": set()}
        by_persona[p]["scores"].append(m.get("overall_score", 0))
        by_persona[p]["sessions"].add(m.get("session_id", ""))
    result = []
    for persona, data in by_persona.items():
        result.append({
            "persona": persona,
            "avg_score": round(sum(data["scores"]) / len(data["scores"]), 1),
            "session_count": len(data["sessions"]),
        })
    return sorted(result, key=lambda x: x["avg_score"], reverse=True)

@app.get("/session-history")
def session_history():
    evals = list(evaluations.find().sort("generated_at", -1))
    result = []
    for e in evals:
        scores = e.get("scores", extract_scores(e.get("evaluation", "")))
        result.append({
            "session_id":   e.get("session_id"),
            "scenario_id":  e.get("scenario_id", ""),
            "persona":      e.get("persona", "Unknown"),
            "overall_score": scores.get("overall", 0),
            "generated_at": str(e.get("generated_at", "")),
        })
    return jsonable_encoder(result)

# ── Legacy endpoints (kept for Streamlit compatibility) ────────────────────────
@app.get("/history")
def history():
    chats = list(chat_sessions.find({}, {"_id": 0}))
    return jsonable_encoder(chats)

@app.get("/session/{session_id}")
def get_session(session_id: str):
    chats = list(chat_sessions.find({"session_id": session_id}, {"_id": 0}))
    return {"session_id": session_id, "message_count": len(chats), "conversation": jsonable_encoder(chats)}

@app.get("/dashboard")
def dashboard():
    all_metrics = list(training_metrics.find())
    if not all_metrics:
        return {"message": "No training data found"}
    total = len(all_metrics)
    return {
        "total_sessions": total,
        "average_score":  round(sum(m["overall_score"] for m in all_metrics) / total, 2),
        "best_score":     max(m["overall_score"] for m in all_metrics),
        "worst_score":    min(m["overall_score"] for m in all_metrics),
    }