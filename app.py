import streamlit as st
import os
from dotenv import load_dotenv
import google.generativeai as genai
from pypdf import PdfReader
import docx
import json

# --- 1. SETUP & CONFIGURATION ---
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)

# Using the model that worked for you
model = genai.GenerativeModel('gemini-2.5-flash')

# --- 2. SESSION STATE (Memory without login) ---
if 'notes_text' not in st.session_state:
    st.session_state.notes_text = ""
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []

# --- 3. HELPER FUNCTIONS ---

def extract_text_from_file(uploaded_file):
    text = ""
    if uploaded_file.type == "application/pdf":
        reader = PdfReader(uploaded_file)
        for page in reader.pages:
            text += page.extract_text()
    elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        doc = docx.Document(uploaded_file)
        for para in doc.paragraphs:
            text += para.text + "\n"
    return text

def clean_ai_json(response_text):
    """Removes markdown formatting from AI JSON responses so Python can read it."""
    cleaned = response_text.replace('```json', '').replace('```', '').strip()
    return cleaned

# --- 4. FRONTEND UI ---
st.set_page_config(page_title="AI Study Companion", page_icon="📚", layout="wide")

# --- SIDEBAR (Instructions & Reset) ---
with st.sidebar:
    st.header("📚 AI Study Companion")
    st.markdown("**How to use:**")
    st.markdown("1️⃣ Upload your notes (PDF/DOCX)")
    st.markdown("2️⃣ Generate Summary & Key Points")
    st.markdown("3️⃣ Test yourself with Quizzes & Flashcards")
    st.markdown("4️⃣ Ask the AI Tutor any doubts")
    
    st.divider()
    
    # Reset Button to clear memory
    if st.button("🔄 Reset App", use_container_width=True):
        for key in st.session_state.keys():
            del st.session_state[key]
        st.rerun()

st.title("📚Welcome to AI Study Companion")


# File Uploader (Always visible at the top)
uploaded_file = st.file_uploader("Upload your study notes (PDF or DOCX)", type=["pdf", "docx"])

if uploaded_file is not None:
    # Extract text only if it's a new file
    if st.session_state.notes_text == "":
        with st.spinner("Extracting text from file..."):
            st.session_state.notes_text = extract_text_from_file(uploaded_file)
            
    if st.session_state.notes_text.strip() == "":
        st.error("Could not read text. It might be an image-based PDF.")
    else:
        st.success("Notes loaded successfully! Choose a tab below to study.")
        
        # --- TABS ---
        tab1, tab2, tab3, tab4 = st.tabs([" Summary", " ❓Quiz & Questions", " Flashcards", "💬 Ask Tutor"])
        
        # ================= TAB 1: SUMMARY =================
        with tab1:
            st.header("Summary & Key Points")
            
            # Translation Option
            language = st.selectbox("Translate to:", ["English", "Telugu", "Hindi", "Kannada", "Tamil", "Malayalam"])
            
            if st.button("✨ Generate Summary", type="primary", use_container_width=True):
                lang_prompt = f"Translate the final output into {language}." if language != "English" else ""
                prompt = f"""
                You are an expert tutor. Read the following study notes.
                1. Provide a clear, concise summary.
                2. Provide a bulleted list of the top 5 key points.
                {lang_prompt}
                
                Study Notes:
                {st.session_state.notes_text}
                """
                with st.spinner("Generating summary..."):
                    response = model.generate_content(prompt)
                    st.session_state.summary = response.text
                
            if 'summary' in st.session_state:
                st.markdown(st.session_state.summary)
                
                # Download Button
                st.download_button(
                    label="📥 Download Summary as Text",
                    data=st.session_state.summary,
                    file_name="study_summary.txt",
                    mime="text/plain"
                )

        # ================= TAB 2: QUIZ =================
        with tab2:
            st.header("Quiz & Important Questions")
            st.write("Click the button below to generate a quiz based on your notes.")
            
            if st.button(" Generate Quiz", type="primary", use_container_width=True):
                prompt = f"""
                Based on the study notes below, generate:
                1. 5 Multiple Choice Questions (with 4 options each and 1 correct answer).
                2. 3 Important Short Answer Questions.
                
                Return ONLY a valid JSON object. Do not include markdown like ```json.
                Format: {{"mcq": [{{"q": "...", "options": ["A", "B", "C", "D"], "answer": "..."}}], "short_answer": [{{"q": "...", "a": "..."}}]}}
                
                Study Notes:
                {st.session_state.notes_text}
                """
                with st.spinner("Creating quiz..."):
                    response = model.generate_content(prompt)
                    try:
                        quiz_data = json.loads(clean_ai_json(response.text))
                        st.session_state.quiz_data = quiz_data
                    except json.JSONDecodeError:
                        st.error("AI generated an invalid format. Please try again.")

            if 'quiz_data' in st.session_state:
                st.subheader("Multiple Choice Questions")
                for i, q in enumerate(st.session_state.quiz_data.get('mcq', []), 1):
                    st.markdown(f"**Q{i}: {q['q']}**")
                    for opt in q['options']:
                        st.markdown(f"- {opt}")
                    st.markdown(f"*✅ Answer: {q['answer']}*\n---")
                    
                st.subheader("Important Short Answer Questions")
                for i, q in enumerate(st.session_state.quiz_data.get('short_answer', []), 1):
                    st.markdown(f"**Q{i}: {q['q']}**")
                    st.markdown(f"*Answer: {q['a']}*\n---")

        # ================= TAB 3: FLASHCARDS =================
        with tab3:
            st.header("Flashcards")
            st.write("Test your memory with these flashcards.")
            
            if st.button("🃏 Create Flashcards", type="primary", use_container_width=True):
                prompt = f"""
                Extract 10 core concepts from the notes below and create flashcards.
                Return ONLY a valid JSON array of objects. Do not include markdown.
                Format: [{{"front": "Term/Question", "back": "Definition/Answer"}}]
                
                Study Notes:
                {st.session_state.notes_text}
                """
                with st.spinner("Making flashcards..."):
                    response = model.generate_content(prompt)
                    try:
                        st.session_state.flashcards = json.loads(clean_ai_json(response.text))
                    except json.JSONDecodeError:
                        st.error("AI generated an invalid format. Please try again.")

            if 'flashcards' in st.session_state:
                for i, card in enumerate(st.session_state.flashcards, 1):
                    with st.expander(f"Card {i}: {card['front']}"):
                        st.write(f"**Answer:** {card['back']}")

        # ================= TAB 4: ASK TUTOR (CHAT) =================
        with tab4:
            st.header("💬 Ask a Tutor")
            st.write("Ask any questions about your notes. The AI will answer using only your uploaded text.")
            
            # Display chat history
            for message in st.session_state.chat_history:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
            
            # Chat input
            user_question = st.chat_input("Type your question here...")
            
            if user_question:
                # Add user message to history and display it
                st.session_state.chat_history.append({"role": "user", "content": user_question})
                with st.chat_message("user"):
                    st.markdown(user_question)
                
                # Generate AI response
                prompt = f"""
                You are an expert tutor. Answer the student's question using ONLY the context from their notes below. 
                If the answer is not in the notes, say "I cannot find the answer to that in your notes."
                
                Context (Study Notes):
                {st.session_state.notes_text}
                
                Student Question: {user_question}
                """
                with st.spinner("Tutor is thinking..."):
                    response = model.generate_content(prompt)
                    ai_reply = response.text
                
                # Add AI message to history and display it
                st.session_state.chat_history.append({"role": "assistant", "content": ai_reply})
                with st.chat_message("assistant"):
                    st.markdown(ai_reply)

else:
    st.info("⬆ Please upload a PDF or DOCX file to get started!")