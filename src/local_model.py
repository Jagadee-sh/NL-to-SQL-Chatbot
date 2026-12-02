"""
Local Model Fallback for NL-to-SQL.

Lazy-loads google/flan-t5-base via transformers (pipeline("text2text-generation"))
or sqlcoder. Used when rule-based parser misses or USE_LOCAL_MODEL_FALLBACK=true.

Key design goals:
- Lazy import: only loads transformers/torch on first call (app starts fast).
- OOM graceful fallback: returns error message, not crash.
- CPU mode by default (device=-1).
- Prompt engineered for SQL output only.
"""

import logging
import os
from typing import Optional, Dict, Any

logger = logging.getLogger("nl2sql.local_model")

# Global cache for the pipeline (lazy-loaded)
_pipeline: Optional[Any] = None
_model_name: Optional[str] = None


def _lazy_load(model_name: str = "google/flan-t5-base") -> Any:
    """Lazy-load the text2text generation pipeline.

    Imports transformers/torch only when first called, so app startup
    remains fast even if the model is large.
    """
    global _pipeline, _model_name

    if _pipeline is not None:
        return _pipeline

    _model_name = model_name

    try:
        from transformers import pipeline

        # Use CPU mode by default; device=-1 means CPU
        # torch_dtype=float32 to avoid bfloat16 issues on some CPUs
        _pipeline = pipeline(
            "text2text-generation",
            model=model_name,
            device=-1,  # CPU
            torch_dtype="float32",
        )
        logger.info(f"Local model loaded: {model_name}")
        return _pipeline
    except ImportError as e:
        logger.error(f"transformers not available: {e}")
        raise
    except Exception as e:
        logger.error(f"Failed to load local model {model_name}: {e}")
        raise


def generate(question: str, schema: str, model_name: str = "google/flan-t5-base") -> str:
    """Generate SQL from a natural language question using a local model.

    Prompt format: "<schema>\n\nQuestion: <question>\n\nSQL:"
    Returns only the SQL string, stripped of markdown and extra whitespace.
    Handles OOM gracefully by returning an error message.
    """
    try:
        pipe = _lazy_load(model_name)
    except Exception as e:
        return f"-- Error: could not load local model: {e}"

    # Construct prompt
    prompt = f"{schema}\n\nQuestion: {question}\n\nSQL:"

    try:
        # Generate with reasonable limits for CPU
        outputs = pipe(
            prompt,
            max_new_tokens=256,
            do_sample=False,
            temperature=0.0,
        )
        # Extract generated text
        generated = outputs[0]["generated_text"]

        # Strip anything before "SQL:" if model includes prompt in output
        sql_mark = "SQL:"
        idx = generated.upper().find(sql_mark)
        if idx != -1:
            generated = generated[idx + len(sql_mark):]

        # Strip markdown fences if present
        generated = re.sub(r"^```sql\s*", "", generated, flags=re.IGNORECASE)
        generated = re.sub(r"\s*```$", "", generated, flags=re.IGNORECASE)

        # Trim and return
        generated = generated.strip()
        # Remove any trailing prompt remnants
        for remnant in ["Question:", "SQL:", "\n\n"]:
            generated = generated.replace(remnant, "")

        logger.info(f"Local model generated SQL: {generated[:80]}...")
        return generated.strip()

    except Exception as e:
        logger.error(f"Local model generation failed: {e}")
        # Return a safe error SQL that the executor will catch
        return f"-- Error: local model generation failed: {e}"


def is_available() -> bool:
    """Check if the local model can be loaded (quick availability test)."""
    try:
        _ = _lazy_load()
        return True
    except Exception:
        return False