Local Intelligent Procedure Manager (Gestor Inteligente de Trámites)

This system is an administrative assistant leveraging local RAG and Function Calling through Ollama.

Prerequisites (Linux Mint Setup)

Make sure you have Python 3.10+, SQLite3, and Ollama installed.

Start Ollama service:

sudo systemctl start ollama


Download required models:

ollama pull llama3.2:1b
ollama pull nomic-embed-text


Installation & Setup

Navigate to your workspace directory:

cd ~/Escritorio/python


Initialize your virtual environment and install the required libraries:

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt


System Execution Pipeline

Ingest the Knowledge Base (RAG):

python app/rag/ingest.py


Launch the CLI Application:

python app/main.py


Run Unit Tests:

python -m unittest discover -s tests
