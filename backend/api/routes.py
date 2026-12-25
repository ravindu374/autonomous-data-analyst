from typing import Literal, Optional

from fastapi import APIRouter, UploadFile, File
import pandas as pd
from services.visualization_service import generate_charts
from agents.workflow import build_workflow
from utils.json_cleaner import clean_for_json
from pydantic import BaseModel
from services.rag_service import rag_service
from database.query_executor import run_query
from database.schema_extractor import schema_overview
from services.schema_vector_service import schema_service
from services.sql_generator import generate_sql
from services.result_explainer import explain_result
from services.sql_generator import validate_sql
from services.intent_analyzer import analyze_intent
from services.sql_fixer import fix_sql
from services.sql_safety import REJECTION_PREFIX
from services import pipelines

router = APIRouter()

@router.post("/upload-dataset")
async def upload_dataset(file: UploadFile = File(...)):

    try:
        df = pd.read_csv(file.file, encoding="latin-1")
        

        workflow = build_workflow()

        result = workflow.invoke({
            "dataframe": df
        })

        # Remove dataframe before returning response
        if "dataframe" in result:
            del result["dataframe"]

        rag_service.build_index(result["analysis"])
        # result["context"] = str(result["analysis"])
        return clean_for_json(result)
        

    except Exception as e:
        import traceback
        traceback.print_exc()  # prints full error to terminal
        return {"error": str(e)}
    
class ChatRequest(BaseModel):
    question: str


class AskRequest(BaseModel):
    question: str
    pipeline: Optional[Literal["chess", "classic"]] = None  # None = PIPELINE from .env

@router.post("/chat-with-data")

async def chat_with_data(request: ChatRequest):

    answer = rag_service.query(request.question)

    return {"answer": answer}

@router.get("/test-db")
def test_db():
    query = "SELECT * FROM sales_data LIMIT 5;"
    return run_query(query)

@router.get("/schema-overview")
def get_schema_overview():
    # Tables, columns and row counts for the UI; also serves as its "connected" check.
    # Also says which pipeline answers by default (Step 14).
    choice = {"pipeline": pipelines.DEFAULT, "pipelines": list(pipelines.PIPELINES)}
    try:
        return {**schema_overview(), **choice}
    except Exception as e:
        return {"tables": [], "error": str(e), **choice}

@router.get("/build-schema-index")
def build_schema():
    # Every search index for the current database: the classic table index and
    # CHESS's column and value indexes (Step 14). Run it after changing DB_NAME.
    counts = pipelines.rebuild_indexes()
    return {"message": "Schema indexed successfully", **counts}

@router.post("/identify-tables")
def identify_tables(request: ChatRequest):

    result = schema_service.get_relevant_schema(request.question)

    return {"relevant_schema": result}

@router.post("/generate-sql")
def generate_sql_query(request: ChatRequest):

    schema = schema_service.get_relevant_schema(request.question)

    sql = generate_sql(
        request.question,
        "\n".join(schema["schema_text"])
    )

    return {
        "tables": schema["tables"],
        "sql": sql
    }

@router.post("/ask-database")
def ask_database(request: AskRequest):
    # The steps live in services/classic_pipeline.py and services/chess/, so the
    # evaluation script runs exactly the same code as this route. The answer says
    # which pipeline ran; a CHESS answer also carries the trace the UI shows.
    return pipelines.answer(request.question, request.pipeline)
