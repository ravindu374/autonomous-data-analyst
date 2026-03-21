from services.ai_service import llm

def analyze_intent(question):

    prompt = f"""
    You are an expert data analyst.

    Analyze the user's question and extract intent.

    Return JSON with:
    - intent (aggregation, filtering, grouping, etc.)
    - operation (max, min, avg, count, sum, etc.)
    - target (what user is asking about)

    Question:
    {question}

    Return ONLY JSON.
    """

    response = llm.invoke(prompt)

    return response.strip()