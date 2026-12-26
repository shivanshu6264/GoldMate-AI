"""Local FastAPI demo. Never expose user-selected identities to the internet."""
import logging
import os
from contextlib import asynccontextmanager
from threading import Event, Thread
from typing import Annotated, Literal

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import core
from .chat import route
from .service import Service
from .store import record

User = Annotated[str, Header(alias="X-User",pattern=r"^[a-zA-Z0-9_-]{1,48}$")]
Key = Annotated[str, Header(alias="Idempotency-Key",pattern=r"^[a-zA-Z0-9_.:-]{1,96}$")]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)


class Chat(Body):
    message: str = Field(min_length=1,max_length=800)


class Buy(Body):
    amount: str = Field(pattern=r"^[0-9]{1,9}(\.[0-9]{1,2})?$",examples=["333.33"])


class Plan(Buy):
    frequency: Literal["daily","weekly","monthly"]
    start: str | None = None
    day: int | None = Field(default=None,ge=1,le=31,strict=True)


def create_app(path=None, clock=core.now, worker=True):
    service = Service(path or os.getenv("GOLD_DB","data/gold.db"), clock)

    @asynccontextmanager
    async def lifespan(_):
        stop = Event()
        def settle():
            while not stop.is_set():
                try:
                    service.tick()
                except Exception:
                    logging.exception("Settlement failed. Transaction rolled back.")
                stop.wait(30)
        thread = Thread(target=settle,daemon=True)
        if worker:
            thread.start()
        try:
            yield
        finally:
            stop.set()
            if worker:
                thread.join(timeout=5)

    app = FastAPI(title="GoldMate • local simulation",version="1.0",lifespan=lifespan)
    app.state.service = service

    @app.exception_handler(core.Problem)
    async def rejected(request: Request, exc: core.Problem):
        return JSONResponse({"error":exc.message},status_code=exc.status)

    def run(user,key,action,**params):
        status,body = service.execute(user,key,action,params)
        return JSONResponse(body,status_code=status)

    @app.get("/health")
    def health():
        return {"ok":True,"mode":"simulation","scheduler":worker}

    @app.get("/price")
    def price():
        return {"inr_per_g":str(core.rate()),"gst_percent":3,"simulated":True}

    @app.post("/chat")
    def chat(body:Chat,user:User,key:Key):
        at = clock()
        try:
            action,params = route(body.message,at.date())
        except core.Problem as exc:
            with service.db.write() as db:
                record(db,user,at,"invalid_message",key=key,reason=exc.message)
            raise
        with service.db.write() as db:
            record(db,user,at,"message",key=key,intent=action,
                   summary=params if action=="reply" else {"request":params})
        if action=="reply":
            return params
        return run(user,key,action,**params)

    @app.post("/quotes")
    def preview(body:Buy,user:User,key:Key):
        return run(user,key,"buy",**body.model_dump())

    @app.post("/plans")
    def plan(body:Plan,user:User,key:Key):
        return run(user,key,"sip",**body.model_dump())

    @app.post("/confirm/{offer_id}")
    def confirm(offer_id:str,user:User,key:Key):
        return run(user,key,"confirm",offer_id=offer_id)

    @app.post("/plans/{plan_id}/{operation}")
    def change(plan_id:str,operation:Literal["pause","resume","cancel"],user:User,key:Key):
        return run(user,key,operation,plan_id=plan_id)

    @app.get("/plans")
    def plans(user:User):
        return service.db.rows("plans",user)

    @app.get("/ledger")
    def ledger(user:User):
        return service.db.rows("ledger",user)

    @app.get("/events")
    def events(user:User):
        return service.db.rows("events",user)
    return app
