from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth_routes import router as auth_router
from app.api.routes import router as agent_router
from app.auth.session import require_user
from app.plugins import auto_discover

app = FastAPI(title="AI Agent", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Discover and register plugins
auto_discover()

# Include routers
app.include_router(auth_router)
# Every agent endpoint needs a signed-in, approved user; /auth and /health stay open.
app.include_router(agent_router, dependencies=[Depends(require_user)])


@app.get("/health")
async def health():
    return {"status": "ok"}
