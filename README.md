# Autonomous Data Analyst System

An AI-powered system that allows users to query a PostgreSQL database using natural language.

## Features

* Natural Language → SQL generation
* Automatic schema understanding using vector database
* Multi-table JOIN query support
* Self-correcting SQL (error handling with LLM)
* Result explanation using AI
* Chat-based frontend interface
* Fully Dockerized system

---

## Architecture

User Query → Intent Analysis → Schema Retrieval → SQL Generation → Query Execution → Result Explanation

---

## Tech Stack

* Backend: FastAPI
* Frontend: Next.js (React)
* Database: PostgreSQL
* AI Models: Ollama (Llama3)
* Vector DB: ChromaDB
* Frameworks: LangChain, LlamaIndex
* Deployment: Docker

---

## Setup (Local)

### 1. Start Ollama

ollama serve

### 2. Run Backend

cd backend
uvicorn main:app --reload

### 3. Run Frontend

cd frontend
npm run dev

---

## Run with Docker

docker-compose up --build

---

## Example Queries

* "Top customers by revenue"
* "Best selling products"
* "Revenue by payment method"
* "Monthly sales trend"

---

## Future Improvements

* Chart visualization
* Multi-turn memory
* Query optimization
* Cloud deployment

---

## Author

Ravindu Lakshan