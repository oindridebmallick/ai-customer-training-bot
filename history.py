from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)

from reportlab.lib.styles import (
    getSampleStyleSheet
)
from pymongo import MongoClient
from dotenv import load_dotenv
import streamlit as st
import os
import pandas as pd
import plotly.express as px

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
scores_data = []

for e in all_evaluations:

    evaluation_text = e.get(
        "evaluation",
        ""
    )

    overall_score = 0

    try:

        for line in evaluation_text.split("\n"):

            if "OVERALL_SCORE" in line:

                overall_score = int(
                    line.split(":")[1].strip()
                )

    except:

        overall_score = 0

    scores_data.append(
        {
            "Session": e.get(
                "session_id",
                "Unknown"
            ),
            "Score": overall_score
        }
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
    score_df = pd.DataFrame(
        scores_data
    )
    persona_scores = []

    for e in all_evaluations:

        evaluation_text = e.get(
            "evaluation",
            ""
        )

        overall_score = 0

        try:

            for line in evaluation_text.split("\n"):

                if "OVERALL_SCORE" in line:

                    overall_score = int(
                        line.split(":")[1].strip()
                    )

        except:

            overall_score = 0

        persona_scores.append(
            {
                "Persona": e.get(
                    "persona",
                    "Unknown"
                ),
                "Score": overall_score
            }
        )

    persona_df = pd.DataFrame(
        persona_scores
    )
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Sessions",
        len(df)
    )

    col2.metric(
        "Average Score",
        round(
            score_df["Score"].mean(),
            1
        )
    )

    col3.metric(
        "Best Score",
        score_df["Score"].max()
    )

    st.divider()

    
    st.subheader(
        "📈 Training Performance"
    )

    if not score_df.empty:

        fig = px.line(
            score_df,
            x="Session",
            y="Score",
            markers=True,
            title="Overall Score by Session"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )
        st.subheader(
            "🎭 Persona Performance"
        )

        if not persona_df.empty:

            persona_avg = (
                persona_df
                .groupby("Persona")["Score"]
                .mean()
                .reset_index()
            )

            fig2 = px.bar(
                persona_avg,
                x="Persona",
                y="Score",
                title="Average Score by Persona"
            )

            st.plotly_chart(
                fig2,
                use_container_width=True
            )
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
            if st.button(
                "📄 Download PDF Report"
            ):
                    pdf_name = (
                        f"{selected_session}_report.pdf"
                    )

                    doc = SimpleDocTemplate(
                        pdf_name
                    )

                    styles = getSampleStyleSheet()

                    content = []

                    content.append(
                        Paragraph(
                            "AI Customer Training Report",
                            styles["Title"]
                        )
                    )

                    content.append(
                        Spacer(1, 12)
                    )
                    content.append(
                        Paragraph(
                            f"Session ID: {selected_session}",
                            styles["Normal"]
                        )
                    )

                    content.append(
                        Spacer(1, 12)
                    )
                    content.append(
                        Paragraph(
                            "Transcript",
                            styles["Heading2"]
                        )
                    )
                    for msg in session_messages:

                        content.append(
                            Paragraph(
                                f"<b>{msg['speaker']}</b>: {msg['message']}",
                                styles["Normal"]
                            )
                        )

                        content.append(
                            Spacer(1, 12)
                        )

                    # Evaluation Section

                    content.append(
                        Paragraph(
                            "Evaluation",
                            styles["Heading2"]
                        )
                    )

                    content.append(
                        Paragraph(
                            evaluation["evaluation"],
                            styles["Normal"]
                        )
                    )

                    # Build PDF ONCE

                    doc.build(content)

                    with open(
                        pdf_name,
                        "rb"
                    ) as pdf_file:

                        st.download_button(
                            label="⬇ Download Report",
                            data=pdf_file,
                            file_name=pdf_name,
                            mime="application/pdf",
                            key=f"download_{selected_session}"
                        )

                                        