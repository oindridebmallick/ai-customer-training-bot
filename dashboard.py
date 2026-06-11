import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
import streamlit as st
import os

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("DB_NAME")]

training_metrics = db["training_metrics"]

st.set_page_config(
    page_title="Training Dashboard",
    layout="wide"
)

st.title("📈 AI Training Analytics Dashboard")

all_metrics = list(
    training_metrics.find()
)

if len(all_metrics) == 0:

    st.warning(
        "No training data found."
    )

else:

    total_sessions = len(all_metrics)

    avg_overall = sum(
        m["overall_score"]
        for m in all_metrics
    ) / total_sessions

    avg_comm = sum(
        m["communication_score"]
        for m in all_metrics
    ) / total_sessions

    avg_conf = sum(
        m["confidence_score"]
        for m in all_metrics
    ) / total_sessions

    avg_obj = sum(
        m["objection_score"]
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

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(
            "Total Sessions",
            total_sessions
        )

    with col2:
        st.metric(
            "Best Score",
            best_score
        )

    with col3:
        st.metric(
            "Worst Score",
            worst_score
        )

    st.divider()

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Average Overall",
            round(avg_overall, 2)
        )

    with col2:
        st.metric(
            "Average Communication",
            round(avg_comm, 2)
        )

    with col3:
        st.metric(
            "Average Confidence",
            round(avg_conf, 2)
        )

    with col4:
        st.metric(
            "Average Objection",
            round(avg_obj, 2)
        )
        st.divider()

        st.subheader(
            "📈 Improvement Trend"
        )

        df = pd.DataFrame(all_metrics)

        chart_df = df[
            [
                "overall_score",
                "communication_score",
                "confidence_score",
                "objection_score"
            ]
        ]

        st.line_chart(chart_df)

        st.divider()

        st.subheader(
            "🏆 Personal Best"
        )

        best_session = max(
            all_metrics,
            key=lambda x: x["overall_score"]
        )

        st.success(
            f"""
        Best Session Score: {best_session['overall_score']}

        Persona:
        {best_session['persona']}

        Difficulty:
        {best_session['difficulty']}
        """
        )