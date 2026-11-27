"""Limits and model settings for one trial."""

MAX_STEPS = 30                 # model requests per trial
WARN_STEPS_LEFT = 5            # warn the model this many steps before the limit
MAX_OUTPUT_TOKENS = 8192       # per reply, reasoning included
REQUEST_TIMEOUT_S = 90         # per model request; the client retries timeouts
EFFORTS = ["high", "medium", "low", "none"]  # reasoning effort ladder; lowered after a capped reply
DEFAULT_MODEL = "gpt-6-luna"
DEFAULT_EFFORT = "medium"     # where a trial starts on the ladder
MAX_ERR_INTERNAL_REJECTS = 2   # times an unjustified OUTCOME_ERR_INTERNAL is sent back
SHOW_MATCHES = 50              # search/find results shown before an explicit truncation marker
MAX_FORMAT_CHECKS = 2           # times invalid staged records are sent back
