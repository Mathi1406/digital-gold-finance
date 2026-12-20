from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse

from app.api.v1 import digital_gold_trading
from app.core.config import get_settings
from app.core.database import Base, engine
import app.models  # noqa: F401
import app.models.digital_gold_ext  # noqa: F401
from app.main import app as base_app

settings = get_settings()

# Ensure new extension tables exist without altering existing migrations
Base.metadata.create_all(bind=engine)

# Register new /api/v1/digital-gold routes onto a fresh wrapper app that delegates to base_app
app = FastAPI(title=f"{settings.APP_NAME} + Digital Gold Trading")
app.include_router(digital_gold_trading.router, prefix=settings.API_V1_PREFIX)

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@app.get("/digital-gold", include_in_schema=False)
def serve_digital_gold_ui():
    dg_html = FRONTEND_DIST / "digital-gold.html"
    if dg_html.exists():
        return FileResponse(str(dg_html))
    return {"detail": "Digital Gold Trading UI not built"}


# Mount the existing CRM application at root so all existing routes & SPA continue to work untouched
app.mount("/", base_app)
