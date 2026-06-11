import edge_tts
import asyncio
from streamlit_mic_recorder import mic_recorder
import whisper
import tempfile
from pymongo import MongoClient
from dotenv import load_dotenv
import streamlit as st
from streamlit_mic_recorder import mic_recorder
import ollama
import os
import uuid
from datetime import datetime

load_dotenv()

# MongoDB
client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("DB_NAME")]

with open(
    "knowledge/product.txt",
    "r",
    encoding="utf-8"
) as f:

    product_info = f.read()

personas = db["personas"]
chat_sessions = db["chat_sessions"]
evaluations = db["evaluations"]
training_metrics = db["training_metrics"]

@st.cache_resource
def load_whisper():
    return whisper.load_model("base")

whisper_model = load_whisper()

st.set_page_config(
    page_title="AI Customer Training",
    layout="wide"
)

st.title("🤖 AI Customer Training System")

async def generate_voice(text):

    communicate = edge_tts.Communicate(
        text,
        voice="en-US-AriaNeural"
    )

    await communicate.save(
        "customer_reply.mp3"
    )

# Session Creation

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())[:8]

st.info(
    f"Current Session ID: {st.session_state.session_id}"
)

difficulty = st.selectbox(
    "Choose Customer Difficulty",
    ["Easy", "Medium", "Hard", "Very Hard"]
)

persona = personas.find_one(
    {"difficulty": difficulty}
)

if persona:

    col1, col2 = st.columns([1, 2])

    with col1:
        st.image(
            "https://placehold.co/250x300",
            caption="AI Customer Avatar"
        )

    with col2:

        st.subheader(persona["persona_name"])

        st.write(
            f"**Style:** {persona['conversation_style']}"
        )

        st.write(
            f"**Industry:** {persona['industry']}"
        )

        st.write(
            f"**Customer Type:** {persona['customer_type']}"
        )

    st.divider()

    # Chat History

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:

        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat Input
    st.subheader("🎤 Voice Input")

    

    audio = mic_recorder(
        start_prompt="🎙 Start Recording",
        stop_prompt="⏹ Stop Recording",
        key="voice"
    )
    user_input = None
    if audio:

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".wav"
        ) as temp_audio:

            temp_audio.write(
                audio["bytes"]
            )

            audio_path = temp_audio.name

        result = whisper_model.transcribe(
            audio_path
        )

        voice_text = result["text"]

        st.success(
            f"Recognized: {voice_text}"
        )

        user_input = voice_text

    typed_input = st.chat_input(
        "Talk to the customer..."
    )

    if typed_input:
        user_input = typed_input

  

    if user_input:

        # User Message

        st.session_state.messages.append(
            {
                "role": "user",
                "content": user_input
            }
        )
        

        chat_sessions.insert_one(
            {
                "session_id": st.session_state.session_id,
                "timestamp": datetime.utcnow(),
                "speaker": "user",
                "difficulty": difficulty,
                "persona": persona["persona_name"],
                "message": user_input
            }
        )



        with st.chat_message("user"):
            st.markdown(user_input)

        # Persona Prompt

        system_prompt = f"""
        Product Knowledge:

        {product_info}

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

        IMPORTANT:

        The user is the salesperson.

        You are the customer.

        Never become the salesperson.

        Never claim the salesperson's name, company, or identity as your own.

        If the salesperson tells you their name or company, remember it and refer to them correctly.

        - Act like a real customer.
        - Use the product knowledge above when asking questions.
        - Ask realistic business questions.
        - Stay in character.
        - Never reveal you are AI.
        """

        conversation_history = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]

        for msg in st.session_state.messages:

            if msg["role"] == "user":

                conversation_history.append(
                    {
                        "role": "user",
                        "content": msg["content"]
                    }
                )

            else:

                conversation_history.append(
                    {
                        "role": "assistant",
                        "content": msg["content"]
                    }
                )

        response = ollama.chat(
            model="qwen2.5:3b",
            messages=conversation_history
        )

        ai_response = response["message"]["content"]
        asyncio.run(
            generate_voice(
                ai_response
            )
        )
        audio_file = open(
            "customer_reply.mp3",
            "rb"
        )

        audio_bytes = audio_file.read()

        st.audio(
            audio_bytes,
            format="audio/mp3",
            autoplay=True
        )

        # Customer Message

        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": ai_response
            }
        )
        st.write("Current Session:", st.session_state.session_id)

        chat_sessions.insert_one(
            {
                "session_id": st.session_state.session_id,
                "timestamp": datetime.utcnow(),
                "speaker": "customer",
                "difficulty": difficulty,
                "persona": persona["persona_name"],
                "message": ai_response
            }
        )


        with st.chat_message("assistant"):
            st.markdown(ai_response)

    st.divider()

    # Evaluation Section

    st.subheader("📊 Session Evaluation")
    

    if st.button("Generate Evaluation"):
        conversation = list(
            chat_sessions.find(
                {
                    "session_id": st.session_state.session_id
                }
            )
        )

        transcript = ""

        for msg in conversation:

            transcript += (
                f"{msg['speaker']}: "
                f"{msg['message']}\n"
            )
            evaluation_prompt = f"""
            You are an expert sales trainer.

            Evaluate this sales conversation.

            Conversation:

            {transcript}

            Give:

            1. Communication Score (0-100)
            2. Confidence Score (0-100)
            3. Objection Handling Score (0-100)
            4. Overall Score (0-100)

            Also provide:

            Strengths
            Weaknesses
            Recommendations

            Return in this format:

            Communication: XX
            Confidence: XX
            Objection Handling: XX
            Overall: XX

            Strengths:
            ...

            Weaknesses:
            ...

            Recommendations:
            ...
            """



        messages = list(
            chat_sessions.find(
                {
                    "session_id": st.session_state.session_id
                }
            )
        )

        st.success(
            f"Messages Found: {len(messages)}"
        )

        # Build Transcript

        transcript = ""

        for msg in messages:

            transcript += (
                f"{msg['speaker']}: "
                f"{msg['message']}\n"
            )

        # Evaluation Prompt

        evaluation_prompt = f"""
You are an expert sales trainer.

Analyze the following sales conversation.

Provide scores between 0 and 100.

Example:

OVERALL_SCORE: 78
COMMUNICATION_SCORE: 82
CONFIDENCE_SCORE: 75
OBJECTION_SCORE: 69

Do not use 1-10 ratings.

Use only 0-100 scores.

STRENGTHS:
- point 1
- point 2

WEAKNESSES:
- point 1
- point 2

RECOMMENDATIONS:
- point 1
- point 2
{transcript}
"""
        evaluation_response = ollama.chat(
            model="qwen2.5:3b",
            messages=[
                {
                    "role": "user",
                    "content": evaluation_prompt
                }
            ]
        )
        evaluation_text = (
            evaluation_response["message"]["content"]
        )
        st.subheader(
            "Session Evaluation"
        )

        st.markdown(
            evaluation_text
        )

        with st.spinner("Generating Evaluation..."):

            evaluation_response = ollama.chat(
                model="qwen2.5:3b",
                messages=[
                    {
                        "role": "user",
                        "content": evaluation_prompt
                    }
                ]
            )

            evaluation_text = (
                evaluation_response["message"]["content"]
            )
            
            st.write(evaluation_text)

            # Extract Scores

            import re

            overall_score = 0
            communication_score = 0
            confidence_score = 0
            objection_score = 0

            overall_match = re.search(
                r"OVERALL_SCORE:\s*(\d+)",
                evaluation_text
            )

            communication_match = re.search(
                r"COMMUNICATION_SCORE:\s*(\d+)",
                evaluation_text
            )

            confidence_match = re.search(
                r"CONFIDENCE_SCORE:\s*(\d+)",
                evaluation_text
            )

            objection_match = re.search(
                r"OBJECTION_SCORE:\s*(\d+)",
                evaluation_text
            )

            if overall_match:
                overall_score = int(
                    overall_match.group(1)
                )

            if communication_match:
                communication_score = int(
                    communication_match.group(1)
           )

            if confidence_match:
                confidence_score = int(
                    confidence_match.group(1)
           )

            if objection_match:
                objection_score = int(
                    objection_match.group(1)
                )
                # Convert 1-10 scores to 0-100 if needed

                if overall_score <= 10:
                    overall_score *= 10

                if communication_score <= 10:
                    communication_score *= 10

                if confidence_score <= 10:
                    confidence_score *= 10

                if objection_score <= 10:
                    objection_score *= 10

                st.write("Overall:", overall_score)
                st.write("Communication:", communication_score)
                st.write("Confidence:", confidence_score)
                st.write("Objection:", objection_score)

            # Dashboard Metrics

            st.subheader("📊 Performance Dashboard")

            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric(
                    "Overall",
                    overall_score
                )

            with col2:
                st.metric(
                    "Communication",
                    communication_score
                )

            with col3:
                st.metric(
                    "Confidence",
                    confidence_score
                )

            with col4:
                st.metric(
                    "Objection Handling",
                    objection_score
                )

            st.subheader("📈 Evaluation Report")

            st.markdown(evaluation_text)

            # Save Evaluation

            evaluations.insert_one(
                {
                    "session_id":
                        st.session_state.session_id,

                    "difficulty":
                        difficulty,

                    "persona":
                        persona["persona_name"],

                    "generated_at":
                        datetime.utcnow(),

                    "evaluation":
                        evaluation_text
                }
            )

            # Save Training Metrics

            training_metrics.insert_one(
                {
                    "session_id":
                        st.session_state.session_id,

                    "persona":
                        persona["persona_name"],

                    "difficulty":
                        difficulty,

                    "overall_score":
                        overall_score,

                    "communication_score":
                        communication_score,

                    "confidence_score":
                        confidence_score,

                    "objection_score":
                        objection_score,

                    "created_at":
                        datetime.utcnow()
                }
            )

            st.success(
                "Evaluation and metrics saved to MongoDB!"
            )

            st.divider()

    # Start New Session

    if st.button("🔄 Start New Session"):

        st.session_state.session_id = str(uuid.uuid4())[:8]

        st.session_state.messages = []

        st.success(
            "New session started!"
        )

        st.rerun()