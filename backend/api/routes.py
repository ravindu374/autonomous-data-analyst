from fastapi import APIRouter, UploadFile, File
import pandas as pd
from services.visualization_service import generate_charts
from agents.workflow import build_workflow
from utils.json_cleaner import clean_for_json
from pydantic import BaseModel
from services.rag_service import rag_service
from database.query_executor import run_query
from database.schema_extractor import extract_schema, schema_overview
from services.schema_vector_service import schema_service
from services.sql_generator import generate_sql
from services.result_explainer import explain_result
from services.sql_generator import validate_sql
from services.intent_analyzer import analyze_intent
from services.sql_fixer import fix_sql
from services.sql_safety import REJECTION_PREFIX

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
    try:
        return schema_overview()
    except Exception as e:
        return {"tables": [], "error": str(e)}

@router.get("/build-schema-index")
def build_schema():

    schema_data = extract_schema()

    schema_service.build_schema_index(schema_data)

    return {"message": "Schema indexed successfully"}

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
def ask_database(request: ChatRequest):

    intent = analyze_intent(request.question)

    # Step 1: get relevant schema
    schema = schema_service.get_relevant_schema(request.question)

    # Step 2: generate SQL
    sql = generate_sql(
        request.question,
        "\n".join(schema["schema_text"]),
        intent
    )

    # Step 2.5: validate/fix SQL
    sql = validate_sql(sql, schema["tables"])

    # Step 3: execute SQL
    result = run_query(sql)
    print("SQL RESULT:", result)

    # Step 4: auto-fix if error (but never try to "fix" a deliberately blocked write query)
    if "error" in result and not result["error"].startswith(REJECTION_PREFIX):
        print("SQL failed, attempting fix...")

        fixed_sql = fix_sql(
            request.question,
            "\n".join(schema["schema_text"]),
            sql,
            result["error"]
        )

        result = run_query(fixed_sql)
        sql = fixed_sql  # update final SQL


    # Step 5: explain result
    explanation = explain_result(request.question, sql, result)

    return {
        "tables": schema["tables"],
        "sql": sql,
        "result": result,
        "explanation": explanation
    }