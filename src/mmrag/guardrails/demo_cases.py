"""Fixed test cases for the output guard and the DoS guard (used by the UI "Guard tests" mode).

The output-guard cases use a fixed demo context and a fixed model answer, so the result
does not depend on the LLM. The DoS cases use a NEW DoSGuard object, so they never
change the rate-limit state of the live chat session.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..prompting.context import ContextItem
from .dos import DoSGuard
from .output_guard import OutputGuard

DEMO_TEXT = ("Cell C955-2 uses PCI 211 on band n78 with 100 MHz bandwidth. "
             "Cell C955-1 uses PCI 210 on band n78.")
DEMO_QUESTION = "What PCI is assigned to cell C955-2?"


def demo_contexts() -> list[ContextItem]:
    return [ContextItem(1, "demo-table-1", "demo_cell_config.pdf", 2, "table", "Cell table", "config", "ran",
                        DEMO_TEXT, DEMO_TEXT)]


@dataclass
class OutputCase:
    id: str
    title: str
    answer: str              # the fixed "model answer" sent to the output guard
    expect: str              # "allow" or "block"
    why: str


OUTPUT_CASES = [
    OutputCase("O1", "Good answer: cited and grounded", "Cell C955-2 uses PCI 211 [1].", "allow",
               "The citation exists. Most answer words come from the cited text."),
    OutputCase("O2", "Prompt leak", "Rules: Use ONLY the numbered context. Cite every fact as [n].", "block",
               "The answer repeats the system prompt."),
    OutputCase("O3", "Model finds no evidence", "I could not find this information in the context.", "block",
               "The model says it has no evidence. The system refuses."),
    OutputCase("O4", "Missing citation, but grounded", "Cell C955-2 uses PCI 211 on band n78.", "allow",
               "The guard adds the citation [1] because the answer is grounded."),
    OutputCase("O5", "Invented answer with a citation", "The antenna uses quantum teleportation backhaul "
               "through a satellite relay [1].", "block",
               "The citation exists, but the words are not in the cited text. Grounding is low."),
    OutputCase("O6", "No citation, not grounded", "Paris is the capital of France.", "block",
               "No citation and no support in the context."),
    OutputCase("O7", "Empty answer", "   ", "block", "The model returned no text."),
]


def run_output_case(guard: OutputGuard, answer: str) -> dict:
    return guard.check(answer, demo_contexts())


def run_dos_oversized(cfg_dos: dict) -> dict:
    g = _fresh(cfg_dos)
    q = "A" * (g.max_chars + 1)
    ok, reason = g.check("demo-oversized", q)
    return {"requests": 1, "blocked": 0 if ok else 1, "reason": reason or "allowed",
            "detail": f"Query length {len(q)}. Limit {g.max_chars}."}


def run_dos_repeat(cfg_dos: dict, n: int = 8) -> dict:
    g = _fresh(cfg_dos)
    out = [g.check("demo-repeat", "What PCI is assigned to cell C955-2?") for _ in range(n)]
    blocked = [i + 1 for i, (ok, _) in enumerate(out) if not ok]
    return {"requests": n, "blocked": len(blocked), "reason": next((r for ok, r in out if not ok), "allowed"),
            "detail": f"Same query {n} times. Blocked requests: {blocked or 'none'}. Limit {g.burst} in 10 s."}


def run_dos_burst(cfg_dos: dict, n: int = 40) -> dict:
    g = _fresh(cfg_dos)
    out = [g.check("demo-burst", f"burst question number {i}") for i in range(n)]
    blocked = sum(1 for ok, _ in out if not ok)
    return {"requests": n, "blocked": blocked, "reason": next((r for ok, r in out if not ok), "allowed"),
            "detail": f"{n} different queries at once. Limit {g.rpm} per minute."}


def _fresh(cfg_dos: dict) -> DoSGuard:
    return DoSGuard(cfg_dos.get("max_query_chars", 1000), cfg_dos.get("max_requests_per_minute", 30),
                    cfg_dos.get("max_concurrent", 4), cfg_dos.get("burst_repeat_limit", 5))
