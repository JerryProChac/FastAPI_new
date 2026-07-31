def generate_challenger_prompt(incumbent_prompt: str) -> str:
    """Produce a variant of an underperforming playbook prompt to test
    head-to-head against the incumbent.

    This is a naive, rule-based rewrite — tightening the opener and
    adding an explicit call-to-action, two cheap, high-leverage levers
    on reply rate — used as a placeholder until an LLM is wired into
    this backend for real variant generation. Everything downstream
    (shadow traffic, promotion, retirement) is unaffected by swapping
    this out later; only this function needs to change.
    """
    stripped = incumbent_prompt.strip()
    return f"Quick one — {stripped} Worth grabbing 10 minutes this week?"
