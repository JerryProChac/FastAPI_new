from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["ui"], include_in_schema=False)

_INDEX_HTML = (Path(__file__).resolve().parent.parent.parent / "web" / "index.html").read_text()


@router.get("/", response_class=HTMLResponse)
def dashboard() -> str:
    """The single-page dashboard: worklist, pipeline, command bar, quick
    add, recent activity, and the weekly digest — all backed by the
    same JSON API everything else in this app uses."""
    return _INDEX_HTML
