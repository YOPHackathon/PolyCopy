from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import polymarket, wallets

app = FastAPI(title="Simulator Backend API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://localhost:5173",
        "http://localhost:5000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(polymarket.router)
app.include_router(wallets.router)

@app.get("/test")
async def test_endpoint():
    return {"status": "success", "message": "Test endpoint is working properly"}
