from sqlalchemy import create_engine

# Replace with your actual credentials
DATABASE_URL = "postgresql://postgres:5766lakshan@localhost:5432/postgres"

engine = create_engine(DATABASE_URL)