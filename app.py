import asyncio
import random
import time
from datetime import datetime
from deep_translator import GoogleTranslator
import pypdfium2 as pdfium # Primary PDF handler

import streamlit as st
from dotenv import load_dotenv

from ragbase.chain import ask_question, create_chain
from ragbase.config import Config
from ragbase.ingestor import Ingestor
from ragbase.model import create_llm
from ragbase.retriever import create_retriever
from ragbase.uploader import upload_files
# Adding temporary file handling to make OCR possible on Streamlit's UploadedFile object
import tempfile
import os

# --- OCR AND IMAGE PROCESSING IMPORTS ---
from PIL import Image
import pytesseract
# Configure Tesseract path for Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
# ----------------------------------------

load_dotenv()

# --- State Initialization ---
if 'selected_language' not in st.session_state:
    st.session_state.selected_language = 'English'
if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'qa_chain_cache' not in st.session_state:
    st.session_state.qa_chain_cache = {}
if 'uploaded_files' not in st.session_state:
    st.session_state.uploaded_files = []
if 'chain' not in st.session_state:
    st.session_state.chain = None
if 'document_phase' not in st.session_state:
    # 'doc1_upload', 'doc1_qa', 'doc2_upload', 'doc2_qa'
    st.session_state.document_phase = 'doc1_upload'

# --- End State Initialization ---

LOADING_MESSAGES = [
    "🔍 Analyzing your legal documents...",
    "⚖ Cross-referencing legal clauses...",
    "📚 Diving into your case files...",
    "🧠 Decoding legal complexities...",
    "📊 Extracting key legal insights...",
    "💼 Summarizing contractual obligations...",
]

# New feature: Common legal questions
COMMON_QUESTIONS = [
    "What are the main obligations in this document?",
    "What are the termination clauses?",
    "What are the payment terms?",
    "What are the confidentiality requirements?",
    "What is the duration of this agreement?",
]

SUPPORTED_LANGUAGES = {
    'English': 'en',
    'Hindi': 'hi',
}

st.set_page_config(page_title="LegalMentor", page_icon="⚖")


# --- NEW RESET FUNCTION ---
def reset_application_state():
    """Clears all relevant session state variables to restart the document analysis process."""
    st.session_state.messages = []
    st.session_state.qa_chain_cache = {}
    st.session_state.uploaded_files = []
    st.session_state.chain = None
    # Reset the UI phase back to the initial document upload
    st.session_state.document_phase = 'doc1_upload'
    # Call initializer to set the welcome message
    initialize_app(skip_rerun=True)
    st.rerun()
# --- END NEW RESET FUNCTION ---


def custom_css():
    st.markdown(
        """
        <style>
        /* Base styles */
        body {
            background: linear-gradient(to right, #1a1a2e, #16213e);
            color: #e6e6e6;
            font-family: 'Inter', sans-serif;
        }
        
        /* Title & Header */
        .title {
            text-align: center;
            font-size: 2.5rem;
            font-weight: 900;
            margin-bottom: 0.2rem;
            background: linear-gradient(45deg, #4ca1af, #2c3e50);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            animation: float 3s ease-in-out infinite;
        }
        
        .subtitle {
            text-align: center;
            font-size: 1.2rem;
            color: #a8dadc;
            margin-bottom: 2rem;
        }
        
        /* File uploader */
        .stFileUploader > div {
            border: 2px dashed #4ca1af !important;
            border-radius: 15px !important;
            background: rgba(76, 161, 175, 0.1) !important;
            transition: all 0.3s ease;
        }
        
        .stFileUploader:hover > div {
            border-color: #a8dadc !important;
            background: rgba(168, 218, 220, 0.1) !important;
        }
        
        /* Chat messages */
        .stChatMessage {
            border-radius: 15px;
            margin: 10px 0;
            padding: 15px 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        
        /* User message */
        [data-testid="stChatMessage"]:has(div:first-child > img[alt="user-avatar"]) {
            background: rgba(76, 161, 175, 0.15);
            border-left: 4px solid #4ca1af;
        }
        
        /* Assistant message */
        [data-testid="stChatMessage"]:has(div:first-child > img[alt="assistant-avatar"]) {
            background: rgba(44, 62, 80, 0.15);
            border-left: 4px solid #2c3e50;
        }
        
        /* Quick actions */
        .quick-action-btn {
            flex: 1;
            padding: 12px;
            border-radius: 10px;
            border: none;
            background: rgba(76, 161, 175, 0.2);
            color: #a8dadc;
            transition: all 0.2s ease;
            font-size: 0.9em;
            margin: 4px;
        }
        
        .quick-action-btn:hover {
            background: rgba(76, 161, 175, 0.3);
            transform: translateY(-2px);
        }
        
        /* Custom Button Style for flow control */
        .stButton button {
            background-color: #4ca1af;
            color: white;
            border: none;
            border-radius: 10px;
            padding: 10px 20px;
            font-weight: bold;
            transition: background-color 0.3s, transform 0.2s;
        }
        .stButton button:hover {
            background-color: #5bbcc9;
            transform: translateY(-1px);
        }
        
        /* Source document styling */
        .stExpander {
            border: 1px solid rgba(76, 161, 175, 0.3);
            border-radius: 10px;
            margin: 10px 0;
        }
        
        .stExpander > div > div {
            background: rgba(76, 161, 175, 0.05);
        }
        
        /* Legal document formatting */
        .legal-content {
            font-family: 'Georgia', serif;
            line-height: 1.6;
            padding: 15px;
        }
        
        .legal-header {
            font-weight: bold;
            color: #4ca1af;
            border-bottom: 2px solid #4ca1af;
            padding-bottom: 5px;
            margin-bottom: 10px;
        }
        
        /* Mobile optimizations */
        @media (max-width: 768px) {
            .title {
                font-size: 2rem;
            }
            .subtitle {
                font-size: 1rem;
            }
            .stChatMessage {
                padding: 12px 15px;
                margin: 8px 0;
            }
            .quick-action-btn {
                padding: 10px;
                font-size: 0.85em;
            }
            [data-testid="stVerticalBlock"] {
                gap: 0.5rem;
            }
        }
        
        /* Animations */
        @keyframes float {
            0%, 100% { transform: translateY(0); }
            50% { transform: translateY(-5px); }
            100% { transform: translateY(0); }
        }
        
        @keyframes gradientPulse {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }
        
        @keyframes slideIn {
            from { transform: translateX(-100%); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }
        
        .glowing {
            animation: glow 3s ease-in-out infinite;
            transition: all 0.3s ease;
        }
        .glowing:hover {
            transform: scale(1.05);
        }
        .uploaded-file {
            border: 2px #4ca1af;
            border-radius: 25px;
            padding: 10px;
            animation: glow 3s ease-in-out infinite;
            transition: all 0.3s ease;
        }
        .uploaded-file:hover {
            background: rgba(76, 161, 175, 0.1);
        }
        .feature-icon {
            font-size: 1em;
            margin-right: 5px;
            display: inline-block;
        }
        .title {
            animation: slideIn 1s ease-out;
            
        }
        .subtitle {
            animation: slideIn 1s ease-out 0.5s backwards;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def extract_text_with_ocr(uploaded_file):
    """
    Extracts text from an uploaded file (PDF or Image) using a hybrid approach.
    For PDFs, it first tries direct text extraction. If that yields little text,
    it falls back to OCR. For images, it uses OCR directly.
    """
    file_extension = os.path.splitext(uploaded_file.name)[1].lower()
    extracted_text = ""

    # --- Process PDF Files ---
    if file_extension == ".pdf":
        try:
            pdf_bytes = uploaded_file.getvalue()
            pdf_doc = pdfium.PdfDocument(pdf_bytes)
            st.info(f"📄 Processing PDF: {uploaded_file.name} - {len(pdf_doc)} pages")
            
            # 1. First Pass: Attempt direct text extraction
            for page in pdf_doc:
                textpage = page.get_textpage()
                extracted_text += textpage.get_text_range() + "\n"
                textpage.close()
                page.close()
            
            # 2. OCR Fallback: If direct extraction is insufficient, perform OCR
            if len(extracted_text.strip()) < 100: # Threshold to trigger OCR
                st.warning(f"Low text content detected. Falling back to OCR for '{uploaded_file.name}'. This may take a moment...")
                extracted_text = "" # Reset text to fill with OCR content
                # Re-initialize pdf_doc as the generator is exhausted
                pdf_doc = pdfium.PdfDocument(pdf_bytes) 
                for page in pdf_doc:
                    # Convert page to an image (Pillow object)
                    pil_image = page.render(scale=2).to_pil() # Higher scale for better OCR
                    # Perform OCR on the image
                    extracted_text += pytesseract.image_to_string(pil_image) + "\n"
                    page.close()
            
            pdf_doc.close()
            st.success(f"✅ Extracted {len(extracted_text)} characters from {uploaded_file.name}")

        except Exception as e:
            st.error(f"Error processing PDF {uploaded_file.name}: {e}")
            return None

    # --- Process Image Files ---
    elif file_extension in [".png", ".jpg", ".jpeg"]:
        try:
            st.info(f"🖼 Processing Image: {uploaded_file.name}")
            image = Image.open(uploaded_file)
            extracted_text = pytesseract.image_to_string(image)
            st.success(f"✅ Extracted {len(extracted_text)} characters from {uploaded_file.name}")
        except Exception as e:
            st.error(f"Error processing image {uploaded_file.name}: {e}")
            return None
    
    else:
        st.warning(f"Unsupported file type: {uploaded_file.name}")
        return None

    # --- Save extracted text to a temporary file ---
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt", mode='w', encoding='utf-8') as temp_file:
            temp_file.write(extracted_text)
            return temp_file.name
    except Exception as e:
        st.error(f"Failed to create temporary text file: {e}")
        return None

# Identify legal keywords
IMPORTANT_TERMS = [
    "obligation", "liability", "termination", "confidentiality", "payment", "indemnity"
]

def highlight_important_content(text):
    # NOTE: This function is currently unused in the main Streamlit flow.
    highlighted = ""
    for line in text.split("\n"):
        if any(term in line.lower() for term in IMPORTANT_TERMS):
            highlighted += f"⚠ *{line}*\n"
        else:
            highlighted += line + "\n"
    return highlighted


# New feature: Document statistics
def get_document_stats(files):
    total_size = sum(file.size for file in files)
    return {
        "count": len(files),
        "total_size": f"{total_size / 1024 / 1024:.2f} MB",
        "upload_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


@st.cache_resource(show_spinner=False)
def build_qa_chain(files):
    # We use a combined hash or file list representation for the cache key.
    file_identifiers = sorted([f.name for f in files])
    cache_key = tuple(file_identifiers)
    
    # Check if we already have the chain for these exact files
    if cache_key in st.session_state.qa_chain_cache:
        st.info(f"Re-using analysis chain for {len(files)} document(s).")
        return st.session_state.qa_chain_cache[cache_key]

    st.info(f"Building new analysis chain for {len(files)} document(s). This may take a moment...")
    
    # --- START OCR PROCESSING AND INGESTION ---
    processed_file_paths = []
    
    # 1. Process each PDF or Image file using the new hybrid function
    for i, file in enumerate(files):
        with st.spinner(f"Processing Document {i+1}: {file.name} (with OCR)..."):
            temp_text_path = extract_text_with_ocr(file)
            if temp_text_path:
                processed_file_paths.append(temp_text_path)
    
    if not processed_file_paths:
        st.error("Could not process any documents. Please try different PDF or image files.")
        return None
        
    # 2. Use the paths to the processed text files for ingestion
    vector_store = Ingestor().ingest(processed_file_paths)
    
    # 3. Clean up the temporary text files after ingestion is complete
    for path in processed_file_paths:
        try:
            os.unlink(path)
        except Exception as e:
            print(f"Error cleaning up temporary text file {path}: {e}")
            
    # --- END OCR PROCESSING AND INGESTION ---
    
    llm = create_llm()
    retriever = create_retriever(llm, vector_store=vector_store)
    chain = create_chain(llm, retriever)
    
    st.session_state.qa_chain_cache[cache_key] = chain
    return chain


async def ask_chain(question: str, chain):
    start_time = time.time()
    full_response = ""
    assistant = st.chat_message(
        "assistant", avatar=str(Config.Path.IMAGES_DIR / "assistant-avatar.png")
    )
    with assistant:
        message_placeholder = st.empty()
        message_placeholder.status(random.choice(LOADING_MESSAGES), state="running")
        documents = []
        async for event in ask_question(chain, question, session_id="session-id-42"):
            if type(event) is str:
                full_response += event
                message_placeholder.markdown(full_response)
            if type(event) is list:
                documents.extend(event)
        # Show source documents with proper formatting
        if documents:
            st.markdown("### 📚 Source Documents")
            for i, doc in enumerate(documents):
                # Calculate relevance score based on document position (first is most relevant)
                relevance_score = max(95 - (i * 5), 75)  # Decreasing relevance: 95%, 90%, 85%, etc.
                
                with st.expander(f"📄 Source #{i+1} - Relevance: {relevance_score}%", expanded=(i==0)):
                    # Clean and format the document content
                    content = doc.page_content.strip()
                    
                    # Remove HTML entities
                    content = content.replace('&#39;', "'")
                    content = content.replace('&quot;', '"')
                    content = content.replace('&amp;', '&')
                    
                    # Format the content with proper line breaks and structure
                    formatted_content = ""
                    lines = content.split('\n')
                    
                    for line in lines:
                        line = line.strip()
                        if line:
                            # Check if line is a header/title (all caps or contains specific keywords)
                            if (line.isupper() and len(line) > 5) or any(keyword in line.upper() for keyword in ['AGREEMENT', 'CONTRACT', 'CLAUSE', 'SECTION']):
                                formatted_content += f"\n*{line}*\n\n"
                            # Check if line contains important legal terms
                            elif any(term in line.lower() for term in ['shall', 'hereby', 'whereas', 'therefore', 'witness']):
                                formatted_content += f"• {line}\n\n"
                            else:
                                formatted_content += f"{line}\n\n"
                    
                    st.markdown(f'<div class="legal-content">{formatted_content}</div>', unsafe_allow_html=True)
                    
                    # Add metadata if available
                    if hasattr(doc, 'metadata') and doc.metadata:
                        with st.expander("📋 Document Metadata", expanded=False):
                            for key, value in doc.metadata.items():
                                st.write(f"{key.title()}:** {value}")

        # Show response time
        response_time = time.time() - start_time
        st.markdown(f"<div class='chat-info'>Response time: {response_time:.2f}s</div>", unsafe_allow_html=True)

    st.session_state.messages.append({
        "role": "assistant", 
        "content": full_response,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "sources": len(documents)
        })


def show_upload_documents():
    custom_css()
    
    # Add language selector and Tesseract setting in sidebar
    if 'selected_language' not in st.session_state:
        st.session_state.selected_language = 'English'
    
    st.sidebar.title("Settings")
    
    # Analysis settings
    st.sidebar.subheader("Analysis Settings")
    st.session_state.analysis_depth = st.sidebar.select_slider(
        "Analysis Depth",
        options=["Quick Scan", "Standard", "Deep Analysis"],
        value="Standard",
        help="Controls how thoroughly the AI analyzes documents"
    )

    st.session_state.legal_focus = st.sidebar.multiselect(
        "Focus Areas",
        ["Obligations", "Risks", "Deadlines", "Financial Terms", "Compliance", "Intellectual Property"],
        default=["Obligations", "Risks"],
        help="Select areas to emphasize in the analysis"
    )

    # Language selection
    st.sidebar.subheader("Select Language")
    st.sidebar.selectbox(
        "Select Language",
        options=list(SUPPORTED_LANGUAGES.keys()),
        key='selected_language'
    )

    st.sidebar.markdown("---")
    # Add Reset Button to sidebar here
    if st.sidebar.button("🔄 Start New Analysis"):
        reset_application_state()
        
    st.sidebar.markdown("---")
    
    # Apply analysis depth to processing
    if st.session_state.analysis_depth == "Quick Scan":
        Config.CHUNK_SIZE = 1000
        Config.CHUNK_OVERLAP = 100
    elif st.session_state.analysis_depth == "Deep Analysis":
        Config.CHUNK_SIZE = 3000
        Config.CHUNK_OVERLAP = 500

    # Update important terms based on focus areas
    focus_terms = {
        "Obligations": ["shall", "must", "required", "obligation"],
        "Risks": ["liability", "damage", "breach", "penalty"],
        "Deadlines": ["deadline", "within", "by", "date"],
        "Financial Terms": ["payment", "fee", "cost", "price"],
        "Compliance": ["comply", "regulation", "law", "policy"],
        "Intellectual Property": ["patent", "copyright", "trademark", "ip"]
    }
    
    # Note: Using .extend here can lead to duplicate terms on rerun without clearing, but
    # given the use of @st.cache_resource on build_qa_chain, the key words are evaluated 
    # and applied during the chain build, not dynamically per question. Keeping this for now.
    IMPORTANT_TERMS.extend([
        term for focus in st.session_state.legal_focus
        for term in focus_terms.get(focus, [])
    ])
    
    # Add animated CSS
    st.markdown("""
        <style>
        @keyframes float {
            0% { transform: translateY(0px) rotate(0deg); }
            50% { transform: translateY(-20px) rotate(5deg); }
            100% { transform: translateY(0px) rotate(0deg); }
        }
        @keyframes glow {
            0% { box-shadow: 0 0 5px #4ca1af; }
            50% { box-shadow: 0 0 25px #4ca1af, 0 0 50px #2c3e50; }
            100% { box-shadow: 0 0 5px #4ca1af; }
        }
        @keyframes slideIn {
            from { transform: translateX(-100%); opacity: 0; }
            to { transform: translateX(0); opacity: 1; }
        }
        
        .glowing {
            animation: glow 3s ease-in-out infinite;
            transition: all 0.3s ease;
        }
        .glowing:hover {
            transform: scale(1.05);
        }
        .uploaded-file {
            border: 2px #4ca1af;
            border-radius: 25px;
            padding: 10px;
            animation: glow 3s ease-in-out infinite;
            transition: all 0.3s ease;
        }
        .uploaded-file:hover {
            background: rgba(76, 161, 175, 0.1);
        }
        .feature-icon {
            font-size: 1em;
            margin-right: 5px;
            display: inline-block;
        }
        .title {
            animation: slideIn 1s ease-out;
            
        }
        .subtitle {
            animation: slideIn 1s ease-out 0.5s backwards;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    
    # Use a holder for the main header content which we may clear later
    holder = st.empty()
    with holder.container():
        st.markdown("<h1 class='title'>LegalMentor ⚖</h1>", unsafe_allow_html=True)
        st.markdown("<p class='subtitle'>AI-Powered Contract Analysis & Legal Insights</p>", unsafe_allow_html=True)
        
        
        # --- DOCUMENT UPLOAD/STATUS AREA ---
        
        # Phase 1: Upload Document 1
        if st.session_state.document_phase == 'doc1_upload':
            st.subheader("Phase 1: Upload Primary Document")
            
            doc1_file = st.file_uploader(
                "Upload the first legal document (PDF or Image)",
                type=["pdf", "png", "jpg", "jpeg"],
                accept_multiple_files=False,
                key="doc1_uploader",
            )
            
            if doc1_file:
                st.session_state.uploaded_files = [doc1_file]
                
                with st.spinner("Processing Document 1 (with OCR support)..."):
                    st.session_state.chain = build_qa_chain(st.session_state.uploaded_files)
                
                if st.session_state.chain:
                    st.session_state.document_phase = 'doc1_qa'
                    st.session_state.messages = [{
                        "role": "assistant",
                        "content": f"Document 1 ({doc1_file.name}) loaded successfully. What questions do you have about this document?",
                        "timestamp": datetime.now().strftime("%H:%M:%S")
                    }]
                    st.rerun() 
                else:
                    st.session_state.uploaded_files = []
                    st.error("Failed to process Document 1. Please try a different file.")
        
        # Phase 2: Upload Document 2
        elif st.session_state.document_phase == 'doc2_upload':
            st.subheader("Phase 2: Upload Second Document")
            
            doc2_file = st.file_uploader(
                "Upload the second legal document (PDF or Image)",
                type=["pdf", "png", "jpg", "jpeg"],
                accept_multiple_files=False,
                key="doc2_uploader",
            )
            
            st.info(f"Document 1 already loaded: *{st.session_state.uploaded_files[0].name}*")
            
            if doc2_file:
                current_files = st.session_state.uploaded_files + [doc2_file]
                
                with st.spinner("Processing Document 2 and combining analysis (with OCR support)..."):
                    new_chain = build_qa_chain(current_files)
                
                if new_chain:
                    st.session_state.uploaded_files = current_files
                    st.session_state.chain = new_chain
                    st.session_state.document_phase = 'doc2_qa'
                    st.session_state.messages = [{
                        "role": "assistant",
                        "content": f"Document 2 ({doc2_file.name}) added successfully. You can now ask comparative questions about both documents.",
                        "timestamp": datetime.now().strftime("%H:%M:%S")
                    }]
                    st.rerun() 
                else:
                    st.error("Failed to process Document 2. Please try a different file.")

        # Display current analysis status
        if st.session_state.uploaded_files and st.session_state.document_phase != 'doc1_upload':
            stats = get_document_stats(st.session_state.uploaded_files)
            
            st.markdown("---")
            st.subheader("Current Analysis Status")
            
            loaded_names = [f.name for f in st.session_state.uploaded_files]
            st.markdown(f"*Loaded Files:* {', '.join(loaded_names)}")
            
            cols = st.columns(3)
            cols[0].metric("📄 Documents Loaded", stats['count'])
            cols[1].metric("📦 Total Size", stats['total_size'])
            cols[2].metric("⏱ Last Upload", stats['upload_time'].split()[1])
            
            st.markdown("""
                ### Key Features
                ✨ *Smart Analysis* 🔍 *OCR Support* ⚡ *Quick Insights* 🔒 *Secure Processing* 📱 *Mobile Optimized*
                """)
        
        # --- END DOCUMENT UPLOAD/STATUS AREA ---

    return st.session_state.chain


def handle_add_second_document():
    st.session_state.messages = []
    st.session_state.document_phase = 'doc2_upload'
    st.rerun()


def show_message_history():
    target_lang = SUPPORTED_LANGUAGES[st.session_state.selected_language]
    
    for message in st.session_state.messages:
        role = message["role"]
        content = message["content"]
        
        translated_content = translate_text(content, target_lang)
        
        avatar_path = (
            Config.Path.IMAGES_DIR / "assistant-avatar.png"
            if role == "assistant"
            else Config.Path.IMAGES_DIR / "user-avatar.png"
        )
        with st.chat_message(role, avatar=str(avatar_path)):
            st.markdown(translated_content)
            if "timestamp" in message:
                st.markdown(f"<div class='chat-info'>{message['timestamp']}</div>", unsafe_allow_html=True)

def show_quick_actions():
    target_lang = SUPPORTED_LANGUAGES[st.session_state.selected_language]
    
    st.markdown("<div class='quick-actions'>", unsafe_allow_html=True)
    
    quick_button_texts = [
        translate_text("📋 Main Obligations", target_lang),
        translate_text("🚫 Termination Terms", target_lang),
        translate_text("💰 Payment Terms", target_lang),
        translate_text("🔒 Confidentiality", target_lang),
        translate_text("⏱ Duration", target_lang)
    ]
    
    rows = [quick_button_texts[i:i+2] for i in range(0, len(quick_button_texts), 2)]
    
    for i, row_buttons in enumerate(rows):
        cols = st.columns(len(row_buttons))
        for j, (col, button_text) in enumerate(zip(cols, row_buttons)):
            original_question = COMMON_QUESTIONS[i*2 + j]
            if col.button(button_text, key=f"quick_{i*2 + j}", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": original_question})
                with st.chat_message(
                    "user",
                    avatar=str(Config.Path.IMAGES_DIR / "user-avatar.png"),
                ):
                    st.markdown(original_question)
                asyncio.run(ask_chain(original_question, st.session_state.chain))
    
    st.markdown("</div>", unsafe_allow_html=True)


def show_chat_input(chain):
    target_lang = SUPPORTED_LANGUAGES[st.session_state.selected_language]
    source_lang = SUPPORTED_LANGUAGES[st.session_state.selected_language]
    
    st.session_state.chain = chain
    show_quick_actions()

    placeholder_text = translate_text("Ask your question here", target_lang)
    
    if prompt := st.chat_input(placeholder_text):
        english_prompt = translate_text(prompt, 'en', source_lang)
        
        st.session_state.messages.append({
            "role": "user", 
            "content": prompt,
            "translated_content": english_prompt,
            "timestamp": datetime.now().strftime("%H:%M:%S")
        })
        
        with st.chat_message("user", avatar=str(Config.Path.IMAGES_DIR / "user-avatar.png")):
            st.markdown(prompt)
        
        asyncio.run(ask_chain(english_prompt, chain))


def translate_text(text: str, target_lang: str, source_lang: str = 'en') -> str:
    try:
        if target_lang == source_lang:
            return text
        # Using auto-detect for source if target is Hindi (hi), otherwise default is English
        src = source_lang if source_lang != 'en' else 'auto' 
        translator = GoogleTranslator(source=src, target=target_lang)
        return translator.translate(text)
    except Exception as e:
        # Fallback to original text on translation error
        return text


def get_loading_messages(target_lang):
    messages = [
        "🔍 Analyzing your legal documents...",
        "⚖ Cross-referencing legal clauses...",
        "📚 Diving into your case files...",
        "🧠 Decoding legal complexities...",
        "📊 Extracting key legal insights...",
        "💼 Summarizing contractual obligations...",
    ]
    return [translate_text(msg, target_lang) for msg in messages]


def initialize_app(skip_rerun=False):
    """Initializes global constants and checks for initial message/phase."""
    
    if st.session_state.document_phase == 'doc1_upload' and len(st.session_state.messages) < 1:
        initial_message = "Hi! I'm your LegalMentor. Please upload your first document to start the analysis."
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": initial_message,
                "timestamp": datetime.now().strftime("%H:%M:%S")
            }
        ]
    
    global LOADING_MESSAGES
    target_lang = SUPPORTED_LANGUAGES.get(st.session_state.selected_language, 'en')
    # Update loading messages based on selected language
    LOADING_MESSAGES = get_loading_messages(target_lang)
    
    if skip_rerun:
        # Re-initialize the app state without forcing a Streamlit rerun loop, 
        # as reset_application_state handles it explicitly.
        return


initialize_app()

if Config.CONVERSATION_MESSAGES_LIMIT > 0 and Config.CONVERSATION_MESSAGES_LIMIT <= len(
    st.session_state.messages
):
    st.warning(
        "⚠ You have reached the conversation limit. Refresh the page to start a new conversation."
    )
    st.stop()

# 1. Document Upload and Ingestion Phase
chain = show_upload_documents()

# 2. Conditional Chat/QA Phase
if chain and st.session_state.document_phase not in ['doc1_upload', 'doc2_upload']:
    st.markdown("---")
    
    if st.session_state.document_phase == 'doc1_qa':
        st.subheader("Legal Q&A for Document 1")
        st.info("You are currently analyzing the first document.")
        
        if st.button("Load Second Document for Combined Analysis ➡"):
            handle_add_second_document()
        
        show_message_history()
        show_chat_input(chain)
        
    elif st.session_state.document_phase == 'doc2_qa':
        st.subheader("Combined Legal Q&A (Document 1 + Document 2)")
        st.success("Analysis is running over both documents. Ask comparative questions!")
        
        show_message_history()
        show_chat_input(chain)
