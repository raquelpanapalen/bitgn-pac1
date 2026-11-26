"""Limits and model settings for one trial."""

MAX_STEPS = 30                 # model requests per trial
WARN_STEPS_LEFT = 5            # warn the model this many steps before the limit
MAX_OUTPUT_TOKENS = 8192       # per reply, reasoning included
REQUEST_TIMEOUT_S = 90         # per model request; the client retries timeouts
EFFORTS = ["medium", "low", "none"]  # reasoning effort; lowered after a capped reply
MAX_ERR_INTERNAL_REJECTS = 2   # times an unjustified OUTCOME_ERR_INTERNAL is sent back
SHOW_MATCHES = 50              # search/find results shown before an explicit truncation marker
ESCALATE_MODEL = ""   # e.g. "gpt-6.1-terra": re-solves a non-OK answer from the untouched copy (off: experiment 7 rejected)
CHECK_MODEL = "openai-decisions:gpt-6-luna"  # fast yes/no checks on the final answer ("" = off)
