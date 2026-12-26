"""Run an isolated application with a controllable clock. No public clock endpoint."""
import os
from datetime import datetime, timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
from goldmate.api import create_app
from goldmate.core import IST


def demo():
    for name in ("PRICE_FILE","GEMINI_MODEL","GEMINI_API_KEY"):
        os.environ.pop(name,None)
    with TemporaryDirectory() as temp:
        clock = datetime(2027,1,31,9,0,tzinfo=IST)
        app = create_app(Path(temp)/"demo.db",lambda:clock,worker=False)
        with TestClient(app,headers={"X-User":"demo-01"}) as client:
            def post(path,key,**data):
                response = client.post(path,json=data,headers={"Idempotency-Key":key})
                response.raise_for_status()
                return response.json()

            print("01  START")
            print("FastAPI | isolated SQLite | synthetic clock | no payments")
            print("GET /health",client.get("/health").json())
            print("GET /price ",client.get("/price").json())
            print("02  ASK")
            question = "Should I buy gold or put it in an FD?"
            reply = post("/chat","q1",message=question)
            print("POST /chat",question)
            print("Intent:",reply["intent"])
            print(reply["message"])
            print("03  REVIEW AND CONFIRM")
            offer = post("/chat","q2",message="Buy gold worth 10 rupees")
            print("POST /chat  Buy gold worth 10 rupees")
            print("Preview",offer["terms"])
            assert not client.get("/ledger").json()
            confirm = "/confirm/"+offer["offer_id"]
            print("POST",confirm)
            tx = post(confirm,"pay1")
            assert tx == post(confirm,"pay1") == post(confirm,"retry-other-key")
            assert len(client.get("/ledger").json()) == 1
            print("One transaction after two retries:",tx["transaction_id"])
            print("04  SET UP A MONTHLY SIP")
            msg = "Start a SIP of Rs 500 in gold every month from the 31st"
            plan = post("/chat","q3",message=msg)
            print("POST /chat",msg)
            print("POST /confirm/"+plan["offer_id"])
            print(post("/confirm/"+plan["offer_id"],"sip1"))
            print("05  RUN THREE INSTALMENTS")
            for month, day in [(1,31),(2,28),(3,31)]:
                clock = clock.replace(month=month,day=day)
                assert app.state.service.tick()==1
                assert app.state.service.tick()==0
                row = client.get("/ledger").json()[-1]
                print(row["due"],"| INR",row["details"]["total_inr"],"|",row["details"]["grams"],
                      "g | duplicate tick: 0 new rows")
            print("Next payment:",client.get("/plans").json()[0]["due"])
            print("06  TRACE demo-01")
            print("GET /events   X-User: demo-01")
            events = client.get("/events").json()
            for row in events:
                d = row["details"]
                print(f"{row['seq']:02}  {row['at'][:10]}  {row['event']:12}",
                      d.get("key") or d.get("transaction",""),d.get("intent",""),d.get("status",""))
            assert len(client.get("/ledger").json())==4
            print("PASS | 1 purchase + 3 instalments | 4 ledger rows")


if __name__=="__main__":
    demo()
