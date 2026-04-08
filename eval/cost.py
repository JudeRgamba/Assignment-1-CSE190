AVG_POST_TOKENS = 80 # Avg length of the 

MISTRAL_INPUT_COST = 0.05  #$0.05/1M
MISTRAL_OUTPUT_COST = 0.18  #$0.18/1M
GPTOSS_INPUT_COST = 0.15   #$0.15/1M
GPTOSS_OUTPUT_COST = 0.60  #$0.60/1M

# ── cost estimation ──────────────────────────────────────────────
def estimate_cost(n_mistral: int, n_gptoss: int) -> float:
    mistral = n_mistral * AVG_POST_TOKENS * (
        MISTRAL_INPUT_COST + MISTRAL_OUTPUT_COST * 0.1
    ) / 1_000_000
    gptoss = n_gptoss * AVG_POST_TOKENS * (
        GPTOSS_INPUT_COST + GPTOSS_OUTPUT_COST * 0.1
    ) / 1_000_000
    return mistral + gptoss