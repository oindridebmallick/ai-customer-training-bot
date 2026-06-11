from pymongo import MongoClient
from dotenv import load_dotenv
import streamlit as st
import os
import pandas as pd

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("DB_NAME")]

evaluations = db["evaluations"]

st.set_page_config(
    page_title="Training History",
    layout="wide"
)

st.title("📜 Training History")

all_evaluations = list(
    evaluations.find().sort(
        "generated_at",
        -1
    )
)

if len(all_evaluations) == 0:

    st.warning(
        "No evaluations found."
    )

else:

    data = []

    for e in all_evaluations:

        data.append(
            {
                "Session ID": e.get("session_id", "N/A"),
                "Persona": e.get("persona", "Unknown"),
                "Difficulty": e.get("difficulty", "Unknown"),
                "Date": str(e.get("generated_at", "N/A"))
            }
        )

    df = pd.DataFrame(data)

    st.dataframe(
        df,
        use_container_width=True
    )
    st.divider()

    selected_session = st.selectbox(
        "Select Session",
        df["Session ID"]
    )
    if selected_session:

        st.subheader("📜 Transcript")

        session_messages = list(
            db["chat_sessions"].find(
                {
                    "session_id": selected_session
                }
            )
        )

        for msg in session_messages:

            st.write(
                f"**{msg['speaker']}**: "
                f"{msg['message']}"
            )
            st.divider()

            st.subheader("📊 Evaluation")

            evaluation = evaluations.find_one(
                {
                    "session_id": selected_session
                }
            )

            if evaluation:

                st.markdown(
                    evaluation["evaluation"]
                )
    