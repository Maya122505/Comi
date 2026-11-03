"""Admin dish catalog on existing approved schema. No destructive delete."""

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field

from backend.app.routers.ingredient_catalog import run
from backend.app.routers.proposals import Body, ProposalRoute, Submit
from backend.app.services import dish_catalog

router = APIRouter(prefix="/api/admin/dishes", tags=["Dish management"], route_class=ProposalRoute)


class Update(Submit):
    expectedToken: str = Field(min_length=64, max_length=64)


class State(Body):
    expectedToken: str = Field(min_length=64, max_length=64)


@router.get("")
def listing(
    request: Request,
    response: Response,
    q: str = "",
    state: Literal["CONG_KHAI", "NGUNG_PHUC_VU"] | None = None,
):
    return run(request, response, False, dish_catalog.listing, q, state)


@router.post("/quote")
def quote(body: Submit, request: Request, response: Response):
    return run(request, response, False, lambda cn: dish_catalog.validate(cn, body.model_dump())[2])


@router.get("/{identity}")
def detail(identity: int, request: Request, response: Response):
    return run(request, response, False, dish_catalog.detail, identity)


@router.post("", status_code=201)
def create(body: Submit, request: Request, response: Response):
    return run(request, response, True, dish_catalog.save, body.model_dump())


@router.put("/{identity}")
def update(identity: int, body: Update, request: Request, response: Response):
    return run(request, response, True, dish_catalog.save, body.model_dump(), identity)


@router.post("/{identity}/stop")
def stop(identity: int, body: State, request: Request, response: Response):
    return run(
        request, response, True, dish_catalog.availability, identity, body.expectedToken, False
    )


@router.post("/{identity}/activate")
def activate(identity: int, body: State, request: Request, response: Response):
    return run(
        request, response, True, dish_catalog.availability, identity, body.expectedToken, True
    )
