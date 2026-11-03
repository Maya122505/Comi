"""Student-only current catalog; historical menu recipe API remains separate."""

from fastapi import APIRouter, Request, Response

from backend.app.routers.proposals import run
from backend.app.services import student_catalog

router = APIRouter(prefix="/api/catalog/dishes", tags=["Student dish catalog"])


@router.get("")
def listing(request: Request, response: Response, q: str = ""):
    return run(request, response, False, student_catalog.listing, q)


@router.get("/{identity}")
def detail(identity: int, request: Request, response: Response):
    return run(request, response, False, student_catalog.detail, identity)
