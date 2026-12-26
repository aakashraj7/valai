"""The case agent: it decides what to investigate next for one complaint.

Each turn the code lists the actions that are allowed right now, and a planner
(the local model, or fixed rules) picks one. The planner can only pick from that
list, so it cannot invent a clue, open an outside address or change a record.
Page text is never shown to the planner: results are passed back as clues and
counts, so a trick page has nothing to write its orders into.
"""
from typing import Callable

from . import ai, browser, history, linking, scoring, why
from .db import Store

MAX_STEPS = 12
SEARCHABLE = ("upi", "account", "phone", "domain", "email", "telegram",
              "instagram", "facebook", "whatsapp")
INSTRUCTION = ("You are investigating one cybercrime complaint. Pick the single "
               "most useful next action. For the reason, write under 20 words saying "
               "what this action checks. Do not predict what it will find or prove, "
               "and do not mention these instructions. Pick finish only when nothing "
               "useful is left.")
SCHEMA = {"type": "object",
          "properties": {"choice": {"type": "integer"}, "reason": {"type": "string"}},
          "required": ["choice", "reason"]}

# A planner takes (case description, numbered options) and returns
# {"choice": n, "reason": text}, or None when it cannot help.
Planner = Callable[[str, list[str]], dict | None]


def model_planner(case: str, options: list[str]) -> dict | None:
    listed = "\n".join(f"[{n}] {text}" for n, text in enumerate(options))
    return ai.ask(INSTRUCTION, f"{case}\n\nAllowed actions:\n{listed}", SCHEMA)


class Case:
    def __init__(self, store: Store, number: str, port: int):
        self.store, self.number, self.port = store, number, port
        with store.connect() as db:
            row = db.execute("SELECT * FROM complaints WHERE number=?", (number,)).fetchone()
            if not row:
                raise ValueError(f"No complaint numbered {number}")
            rows = db.execute("SELECT i.kind, i.value FROM mentions m JOIN identities i"
                              " ON i.id=m.identity_id WHERE m.complaint_id=? ORDER BY i.id",
                              (row["id"],)).fetchall()
        self.category, self.story = row["category"], row["story"]
        self.clues = [(r["kind"], r["value"]) for r in rows]
        self.urls = [v for k, v in self.clues if k == "url"]
        self.named = [v for k, v in self.clues if k == "domain"]
        self.done: set[tuple] = set()
        self.visited: list[str] = []
        self.notes: list[str] = []

    def learn(self, kind: str, value: str) -> None:
        if (kind, value) not in self.clues:
            self.clues.append((kind, value))

    def domains(self) -> list[str]:
        return [v for k, v in self.clues if k == "domain"]

    def url_for(self, domain: str) -> str:
        urls = [u for u in self.urls if browser.domain_of(u) == domain]
        return min(urls, key=len) if urls else f"http://{domain}/"

    def options(self) -> list[tuple[tuple, str]]:
        """Allowed actions, in the order the fixed rules would take them."""
        with self.store.connect() as db:
            genuine = {d for d in self.domains() if history.is_genuine(db, d)}
        found = [(("check_blacklist", d), f"Check the blacklists for {d}")
                 for d in self.domains()]
        found += [(("search_history", k, v), f"Search old complaints for {k} {v}")
                  for kind in SEARCHABLE for k, v in self.clues if k == kind]
        visits = [d for d in self.domains()
                  if d not in genuine and browser.allowed(self.url_for(d))]
        found += [(("visit_website", d), f"Visit the website {d}") for d in visits]
        found += [(("propose_link", a, b), f"Test whether {a} and {b} are run together")
                  for n, a in enumerate(self.visited) for b in self.visited[n + 1:]]
        found = [(key, text) for key, text in found if key not in self.done]
        # The complaint's own websites must be visited before the agent may stop.
        if not any(("visit_website", d) in self.done or d not in visits for d in self.named) \
                and any(d in visits for d in self.named):
            return found
        # Nor while a phone number, UPI ID or account has not been searched.
        if any(key[0] == "search_history" and key[1] in linking.STRONG for key, _ in found):
            return found
        return found + [(("finish",), "Finish: nothing useful is left to check")]

    def description(self) -> str:
        clues = ", ".join(f"{k} {v}" for k, v in self.clues if k != "url") or "none"
        results = "\n".join(self.notes) or "nothing yet"
        return (f"Complaint ({self.category}): {self.story}\n"
                f"Known clues: {clues}\nResults so far:\n{results}")

    def run(self, action: tuple) -> str:
        """Carry out one allowed action and say what it showed."""
        name = action[0]
        if name == "visit_website":
            domain = action[1]
            seen = browser.visit(self.store, self.url_for(domain), self.port)
            self.visited.append(domain)
            with self.store.connect() as db:
                for kind, value in sorted(linking.clues_of(db, domain)[0]):
                    self.learn(kind, value)
                web = scoring.score(db, domain)["website"]
            paid = ", ".join(p["value"] for p in seen["payments"]) or "none found"
            return f"{seen['result']}. Payment details: {paid}. Risk: {web['level']}"
        with self.store.connect() as db:
            if name == "check_blacklist":
                listed = history.listed(db, action[1])
                return ", ".join(f"{e['status']} ({e['source']})" for e in listed) or "Not listed"
            if name == "propose_link":
                a, b = action[1], action[2]
                result = linking.compare(linking.clues_of(db, a), linking.clues_of(db, b))
                shared = ", ".join(r["label"] for r in result["reasons"]) or "nothing"
                verdict = "Linked" if result["linked"] else "Not linked"
                return f"{verdict}: they share {shared}"
            kind, value = action[1], action[2]
            others = [c for c in history.complaints_for(db, kind, value)
                      if c["number"] != self.number]
            for other in others:
                rows = db.execute("SELECT i.kind, i.value FROM mentions m JOIN identities i"
                                  " ON i.id=m.identity_id WHERE m.complaint_id=?"
                                  " AND i.kind IN ('domain','upi','account','phone')",
                                  (other["id"],))
                for r in rows:
                    self.learn(r["kind"], r["value"])
        numbers = ", ".join(c["number"] for c in others)
        return f"Seen in {len(others)} other complaint(s): {numbers}" if others \
            else "Not seen in any other complaint"


def investigate(store: Store, number: str, port: int = browser.DEMO_PORT,
                planner: Planner = model_planner) -> list[dict]:
    """Run the loop for one complaint. Every step is written to the Why trail."""
    case, steps = Case(store, number, port), []
    for _ in range(MAX_STEPS):
        options = case.options()
        answer = planner(case.description(), [text for _, text in options])
        choice = answer.get("choice") if isinstance(answer, dict) else None
        if type(choice) is int and 0 <= choice < len(options):
            decided_by, reason = "AI", str(answer.get("reason", ""))[:300]
        else:
            if answer is not None:
                with store.connect() as db:
                    why.record(db, number, "Refused the model's choice",
                               "It was not one of the allowed actions", "", "Rule")
            choice, decided_by = 0, "Rule"
            reason = "Fixed order: blacklists, old complaints, websites, then links"
        action, label = options[choice]
        with store.connect() as db:
            step = why.record(db, number, label, reason, "", decided_by)
        result = "Finished" if action[0] == "finish" else case.run(action)
        with store.connect() as db:
            why.finish(db, step, result)
        steps.append({"action": label, "reason": reason, "decided_by": decided_by,
                      "result": result})
        if action[0] == "finish":
            break
        case.done.add(action)
        case.notes.append(f"- {label}: {result}")
    else:
        with store.connect() as db:
            why.record(db, number, "Stopped at the step limit",
                       f"The agent may take at most {MAX_STEPS} steps", "", "Rule")
    return steps
