from logger import log

def generate_script(job_id, theme="motivation"):
    """
    Script Agent v1
    Controlled text generation for short-form content.
    """

    log("AGENT", f"Generating script (theme={theme})", job_id)

    # --- TEMP: static fallback (so pipeline never breaks) ---
    # We will replace this with an LLM call next.
    quote = "Discipline is choosing between what you want now and what you want most."
    author = "Abraham Lincoln"

    log("AGENT", "Script generated successfully", job_id)

    return quote, author
