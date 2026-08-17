from fastapi import FastAPI
from api.routes import router
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Autonomous Data Analyst")

app.include_router(router)

@app.get("/")
def root():
    return {"message": "AI Data Analyst API running"}


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # allow all (for demo)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)  

app.mount("/charts", StaticFiles(directory="charts"), name="charts")