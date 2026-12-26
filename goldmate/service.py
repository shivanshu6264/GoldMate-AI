"""All changes to a simulated account go through this transaction boundary."""
import json
from datetime import date, timedelta
from uuid import uuid4

from . import core
from .core import Problem, money, next_due, quote, schedule
from .store import Store, encode, record


class Service:
    def __init__(self, path, clock=core.now):
        self.db = Store(path)
        self.clock = clock

    def execute(self, user, key, action, args):
        payload = encode([action, args])
        with self.db.write() as db:
            at = self.clock()
            old = db.execute("SELECT * FROM requests WHERE user=? AND key=?", (user,key)).fetchone()
            if old:
                if old["payload"] != payload:
                    record(db,user,at,"key_conflict",key=key)
                    return 409, {"error":"Key already used for a different request."}
                record(db,user,at,"retry",key=key)
                return old["status"], json.loads(old["response"])
            db.execute("SAVEPOINT change")
            try:
                result = self._apply(db,at,user,action,args)
                status = 200
            except Problem as exc:
                db.execute("ROLLBACK TO change")
                status, result = exc.status, {"error":exc.message}
            record(db,user,at,action,key=key,params=args,outcome=result,status=status)
            if status < 300:
                db.execute("INSERT INTO requests VALUES(?,?,?,?,?)",
                           (user,key,payload,encode(result),status))
            return status, result

    def _apply(self, db, at, user, action, args):
        if action in ("buy","sip"):
            amount = money(args.get("amount"), 100 if action=="sip" else 10)
            terms = quote(amount)
            if action == "sip":
                terms.update(schedule(at.date(), args.get("frequency"),
                                      args.get("start"), args.get("day")))
            # Same live preview even for a retried chat message with a fresh key.
            row = db.execute("""SELECT id,expires FROM offers WHERE user=? AND kind=?
                             AND terms=? AND expires>? AND result IS NULL""",
                             (user,action,encode(terms),at.isoformat())).fetchone()
            number = row["id"] if row else uuid4().hex
            until = row["expires"] if row else (at+timedelta(minutes=5)).isoformat()
            if not row:
                db.execute("INSERT INTO offers VALUES(?,?,?,?,?,NULL)",
                           (number,user,action,encode(terms),until))
            return {"review":action,"offer_id":number,"expires":until,"terms":terms,
                    "message":"Preview only. Confirm this offer separately. SIP rates refresh on each due date."}
        if action == "confirm":
            number = args["offer_id"]
            offer = db.execute("SELECT * FROM offers WHERE id=? AND user=?",
                               (number,user)).fetchone()
            if not offer:
                raise Problem("Unknown offer for this user.",404)
            if offer["result"]:
                return json.loads(offer["result"])
            if offer["expires"] <= at.isoformat():
                raise Problem("Preview expired. Request a fresh quote.",409)
            terms = json.loads(offer["terms"])
            if offer["kind"] == "buy":
                # Honour an existing rate lock even if the feed has since gone offline.
                self._post(db,user,at,number,terms)
                result = {"transaction_id":number,"receipt":terms}
            else:
                if terms["first"] < str(at.date()):
                    raise Problem("Start date passed. Request a new preview.",409)
                existing = db.execute("""SELECT id FROM plans WHERE user=? AND amount=?
                    AND frequency=? AND anchor=? AND due=? AND state!='cancelled'""",
                    (user,terms["total_inr"],terms["frequency"],terms["anchor"],terms["first"])).fetchone()
                if existing:
                    raise Problem("Matching plan already exists: "+existing["id"],409)
                db.execute("INSERT INTO plans VALUES(?,?,?,?,?,?, 'active')",
                           (number,user,terms["total_inr"],terms["frequency"],terms["anchor"],terms["first"]))
                result = {"plan_id":number,"state":"active","first":terms["first"]}
            db.execute("UPDATE offers SET result=? WHERE id=?",(encode(result),number))
            return result
        if action not in ("pause","cancel","resume"):
            raise Problem("Unknown action.")
        target = args.get("plan_id")
        plans = db.execute("""SELECT * FROM plans WHERE user=? AND state!='cancelled'
                            AND (? IS NULL OR id=?)""",(user,target,target)).fetchall()
        if not plans:
            raise Problem("No matching open SIP.",404)
        if len(plans)!=1:
            raise Problem("Choose a plan_id from your plans.",409)
        plan = plans[0]
        state = {"pause":"paused","resume":"active","cancel":"cancelled"}[action]
        due = date.fromisoformat(plan["due"])
        if action=="resume" and plan["state"]=="paused":
            while due < at.date():
                due = next_due(due,plan["frequency"],plan["anchor"])
        db.execute("UPDATE plans SET state=?,due=? WHERE id=?",(state,str(due),plan["id"]))
        return {"plan_id":plan["id"],"state":state,"next_due":str(due) if state=="active" else None}

    @staticmethod
    def _post(db,user,at,number,terms,plan=None,due=None):
        db.execute("INSERT INTO ledger VALUES(?,?,?,?,?,?)",
                   (number,user,plan,due,at.isoformat(),encode(terms)))
        record(db,user,at,"instalment" if plan else "purchase",transaction=number,
               plan=plan,due=due,receipt=terms)

    def tick(self):
        """Settle due dates atomically, at most 31 per plan per pass."""
        count = 0
        with self.db.write() as db:
            at = self.clock()
            plans = db.execute("SELECT * FROM plans WHERE state='active' AND due<=?",
                               (str(at.date()),)).fetchall()
            for plan in plans:
                due = date.fromisoformat(plan["due"])
                for _ in range(31):
                    if due > at.date():
                        break
                    try:
                        terms = quote(money(plan["amount"],100))
                    except Problem as exc:
                        record(db,plan["user"],at,"deferred",plan=plan["id"],
                               due=str(due),reason=exc.message)
                        break
                    self._post(db,plan["user"],at,uuid4().hex,terms,plan["id"],str(due))
                    due = next_due(due,plan["frequency"],plan["anchor"])
                    db.execute("UPDATE plans SET due=? WHERE id=?",(str(due),plan["id"]))
                    count += 1
        return count
