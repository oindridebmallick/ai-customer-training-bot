from pymongo import MongoClient
from dotenv import load_dotenv
import os
import streamlit as st

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

personas = db["personas"]

st.title("AI Customer Training System")

difficulty = st.selectbox(
    "Choose Customer Difficulty",
    ["Easy","Medium","Hard","Very Hard"]
)

selected_personas = personas.find(
    {"difficulty": difficulty}
)

st.subheader(f"{difficulty} Customer Simulation")

found = False

for persona in selected_personas:

    found = True

    col1, col2 = st.columns([1,2])

    with col1:

        st.image(
            "https://placehold.co/250x300",
            caption="AI Customer Avatar"
        )

    with col2:

        st.write("##", persona["persona_name"])

        st.write(
            "**Conversation Style:**",
            persona["conversation_style"]
        )

        st.write(
            "**Industry:**",
            persona["industry"]
        )

        st.write(
            "**Customer Type:**",
            persona["customer_type"]
        )

    st.write("### Sample Questions")

    for question in persona["sample_questions"]:
        st.write("-", question)

    st.divider()

if not found:
    st.warning("No persona found.")