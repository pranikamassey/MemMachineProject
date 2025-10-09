import re

def normalize_feature_key(tag: str, feature: str) -> str:
    key = f"{tag.strip()}:{feature.strip()}".lower()
    key = re.sub(r"\s+", " ", key)
    return key