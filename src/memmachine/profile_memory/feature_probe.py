# src/memmachine/profile_memory/feature_probe.py
from .util.feature_key import normalize_feature_key

async def extract_features_from_query(llm, query: str) -> set[str]:
    # call your model with READONLY_EXTRACT_PROMPT (no DB writes)
    pairs = await llm.extract_pairs(query)  # implement thin wrapper as you do for UPDATE_PROMPT
    return { normalize_feature_key(p["tag"], p["feature"]) for p in pairs }
