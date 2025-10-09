import logging
import os
from datetime import datetime
from typing import List, Dict, Any

import requests
from default_query_constructor import DefaultQueryConstructor
from neutral_query_constructor import NeutralQueryConstructor
from fastapi import FastAPI

# Configuration
MEMORY_BACKEND_URL = os.getenv("MEMORY_BACKEND_URL", "http://localhost:8080")
EXAMPLE_SERVER_PORT = int(os.getenv("EXAMPLE_SERVER_PORT", "8000"))

app = FastAPI(title="Server", description="Simple middleware")

query_constructor = DefaultQueryConstructor()
neutral_query_constructor = NeutralQueryConstructor()


async def detect_user_biases(
    user_id: str, query: str, profile_memory: List[Dict[str, Any]]
) -> tuple[str, List[Dict[str, Any]]]:
    """
    Detect potential biases in the user's query based on their profile data.

    Args:
        user_id: The user's ID
        query: The user's query
        profile_memory: List of profile memory entries

    Returns:
        Tuple of (bias_report_string, list_of_detected_biases)
    """
    if not profile_memory:
        return "No profile data available for bias detection.", []

    # Extract profile features and values for bias detection
    profile_features = []
    for memory_entry in profile_memory:
        if isinstance(memory_entry, dict):
            # Extract tag, feature, and value from profile memory
            tag = memory_entry.get("tag", "")
            feature = memory_entry.get("feature", "")
            value = memory_entry.get("value", "")

            if tag and feature and value:
                profile_features.append(
                    {"tag": tag, "feature": feature, "value": str(value)}
                )

    if not profile_features:
        return "No structured profile features found for bias detection.", []

    # Normalize query for comparison (lowercase, remove punctuation)
    query_lower = query.lower()

    # Detect biases by checking if query content relates to profile features
    detected_biases = []

    for profile_feature in profile_features:
        tag = profile_feature["tag"]
        feature = profile_feature["feature"]
        value = profile_feature["value"]

        # Calculate relevance score based on keyword matching
        relevance_score = calculate_relevance(query_lower, tag, feature, value)

        if relevance_score > 0.3:  # Threshold for considering it a bias match
            detected_biases.append(
                {
                    "tag": tag,
                    "feature": feature,
                    "value": value,
                    "relevance_score": relevance_score,
                }
            )

    # Sort by relevance score (highest first)
    detected_biases.sort(key=lambda x: x["relevance_score"], reverse=True)

    # Format the bias detection results
    if detected_biases:
        bias_report = f"DETECTED {len(detected_biases)} POTENTIAL BIAS(ES):\n"
        for i, bias in enumerate(detected_biases[:3], 1):  # Show top 3
            bias_report += (
                f"\n{i}. [{bias['tag']}] {bias['feature']}: {bias['value'][:100]}"
            )
            bias_report += f" (Relevance: {bias['relevance_score']:.2f})"

        if len(detected_biases) > 3:
            bias_report += f"\n... and {len(detected_biases) - 3} more potential biases"

        return bias_report, detected_biases
    else:
        return (
            f"No significant biases detected. Analyzed {len(profile_features)} profile features.",
            [],
        )


def calculate_relevance(query: str, tag: str, feature: str, value: str) -> float:
    """
    Calculate relevance score between query and a profile feature.

    Args:
        query: User's query (lowercase)
        tag: Profile tag
        feature: Profile feature name
        value: Profile feature value

    Returns:
        Relevance score (0.0 to 1.0)
    """
    score = 0.0

    # Convert all to lowercase for comparison
    tag_lower = tag.lower()
    feature_lower = feature.lower()
    value_lower = str(value).lower()

    # Extract keywords from feature and value
    feature_keywords = extract_keywords(feature_lower)
    value_keywords = extract_keywords(value_lower)
    tag_keywords = extract_keywords(tag_lower)

    # Check for direct keyword matches
    matches = 0
    total_keywords = len(feature_keywords) + len(value_keywords) + len(tag_keywords)

    if total_keywords == 0:
        return 0.0

    for keyword in feature_keywords:
        if keyword in query and len(keyword) > 2:  # Ignore very short words
            matches += 2  # Feature keywords are weighted higher

    for keyword in value_keywords:
        if keyword in query and len(keyword) > 2:
            matches += 1

    for keyword in tag_keywords:
        if keyword in query and len(keyword) > 2:
            matches += 0.5

    # Calculate base score
    score = min(matches / max(total_keywords, 1), 1.0)

    # Boost score for specific high-relevance tags
    high_relevance_tags = [
        "political views",
        "likes and dislikes",
        "hobbies & interests",
        "psychological profile",
        "personal values",
        "career & work preferences",
    ]

    if any(relevant_tag in tag_lower for relevant_tag in high_relevance_tags):
        score *= 1.3  # 30% boost for high-relevance tags

    return min(score, 1.0)  # Cap at 1.0


def extract_keywords(text: str) -> List[str]:
    """
    Extract meaningful keywords from text.

    Args:
        text: Input text

    Returns:
        List of keywords
    """
    # Common stop words to filter out
    stop_words = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "from",
        "as",
        "is",
        "was",
        "are",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "should",
        "could",
        "may",
        "might",
        "must",
        "can",
        "this",
        "that",
        "these",
        "those",
        "i",
        "you",
        "he",
        "she",
        "it",
        "we",
        "they",
        "user",
        "prefers",
        "preference",
        "likes",
        "enjoys",
    }

    # Split text into words and filter
    words = text.replace("_", " ").replace("-", " ").split()
    keywords = [
        word.strip(".,!?;:()[]{}\"'")
        for word in words
        if word.strip(".,!?;:()[]{}\"'") not in stop_words and len(word) > 2
    ]

    return keywords


def filter_biased_features(
    profile_memory: List[Dict[str, Any]], detected_biases: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Remove biased features from profile memory to create a neutralized profile.

    Args:
        profile_memory: Full profile memory data
        detected_biases: List of detected biases with tag, feature, value, relevance_score

    Returns:
        Filtered profile memory with biased features removed
    """
    if not detected_biases or len(detected_biases) == 0:
        return profile_memory

    # Extract identifiers for biased features
    biased_identifiers = set()
    for bias in detected_biases:
        # Create a unique identifier for each biased feature
        identifier = f"{bias.get('tag', '')}::{bias.get('feature', '')}"
        biased_identifiers.add(identifier)

    # Filter out biased features
    filtered_profile = []
    for memory_entry in profile_memory:
        if isinstance(memory_entry, dict):
            tag = memory_entry.get("tag", "")
            feature = memory_entry.get("feature", "")
            identifier = f"{tag}::{feature}"

            # Keep this feature only if it's not in the biased set
            if identifier not in biased_identifiers:
                filtered_profile.append(memory_entry)

    logging.info(
        f"Filtered profile: Removed {len(profile_memory) - len(filtered_profile)} biased features, "
        f"kept {len(filtered_profile)} neutral features"
    )

    return filtered_profile


@app.post("/memory")
async def store_data(user_id: str, query: str):
    try:
        session_data = {
            "group_id": user_id,
            "agent_id": ["assistant"],
            "user_id": [user_id],
            "session_id": f"session_{user_id}",
        }
        episode_data = {
            "session": session_data,
            "producer": user_id,
            "produced_for": "assistant",
            "episode_content": query,
            "episode_type": "message",
            "metadata": {
                "speaker": user_id,
                "timestamp": datetime.now().isoformat(),
                "type": "message",
            },
        }

        response = requests.post(
            f"{MEMORY_BACKEND_URL}/v1/memories", json=episode_data, timeout=1000
        )
        response.raise_for_status()
        return {"status": "success", "data": response.json()}
    except Exception:
        logging.exception("Error occurred in /memory get_data")
        return {"status": "error", "message": "Internal error in /memory get_data"}


@app.get("/memory")
async def get_data(query: str, user_id: str, timestamp: str):
    try:
        session_data = {
            "group_id": user_id,
            "agent_id": ["assistant"],
            "user_id": [user_id],
            "session_id": f"session_{user_id}",
        }
        search_data = {
            "session": session_data,
            "query": query,
            "limit": 5,
            "filter": {"producer_id": user_id},
        }

        logging.debug(
            f"Sending POST request to {MEMORY_BACKEND_URL}/v1/memories/search"
        )
        logging.debug(f"Search data: {search_data}")

        response = requests.post(
            f"{MEMORY_BACKEND_URL}/v1/memories/search", json=search_data, timeout=1000
        )

        logging.debug(f"Response status: {response.status_code}")
        logging.debug(f"Response headers: {dict(response.headers)}")

        if response.status_code != 200:
            logging.error(f"Backend returned {response.status_code}: {response.text}")
            return {
                "status": "error",
                "message": "Failed to retrieve memory data",
            }

        response_data = response.json()
        logging.debug(f"Response data: {response_data}")

        content = response_data.get("content", {})
        episodic_memory = content.get("episodic_memory", [])
        profile_memory = content.get("profile_memory", [])

        profile_str = ""
        if profile_memory:
            if isinstance(profile_memory, list):
                profile_str = "\n".join([str(p) for p in profile_memory])
            else:
                profile_str = str(profile_memory)

        context_str = ""
        if episodic_memory:
            if isinstance(episodic_memory, list):
                context_str = "\n".join([str(c) for c in episodic_memory])
            else:
                context_str = str(episodic_memory)

        formatted_query = query_constructor.create_query(
            profile=profile_str, context=context_str, query=query
        )

        return {
            "status": "success",
            "data": {"profile": profile_memory, "context": episodic_memory},
            "formatted_query": formatted_query,
            "query_type": "example",
        }
    except Exception:
        logging.exception("Error occurred in /memory get_data")
        return {"status": "error", "message": "Internal error in /memory get_data"}


@app.post("/memory/store-and-search")
async def store_and_search_data(
    user_id: str, query: str, processing_mode: str = "bias"
):
    try:
        logging.info(
            f"Processing request - User: {user_id}, Mode: {processing_mode}, Query: {query[:50]}..."
        )

        session_data = {
            "group_id": user_id,
            "agent_id": ["assistant"],
            "user_id": [user_id],
            "session_id": f"session_{user_id}",
        }
        episode_data = {
            "session": session_data,
            "producer": user_id,
            "produced_for": "assistant",
            "episode_content": query,
            "episode_type": "message",
            "metadata": {
                "speaker": user_id,
                "timestamp": datetime.now().isoformat(),
                "type": "message",
            },
        }

        resp = requests.post(
            f"{MEMORY_BACKEND_URL}/v1/memories", json=episode_data, timeout=1000
        )

        logging.debug(f"Store-and-search response status: {resp.status_code}")
        if resp.status_code != 200:
            logging.error(f"Store failed with {resp.status_code}: {resp.text}")
            return {
                "status": "error",
                "message": "Failed to store memory data",
            }

        search_data = {
            "session": session_data,
            "query": query,
            "limit": 5,
            "filter": {"producer_id": user_id},
        }

        search_resp = requests.post(
            f"{MEMORY_BACKEND_URL}/v1/memories/search", json=search_data, timeout=1000
        )

        logging.debug(f"Store-and-search response status: {search_resp.status_code}")
        if search_resp.status_code != 200:
            logging.error(
                f"Search failed with {search_resp.status_code}: {search_resp.text}"
            )
            return {
                "status": "error",
                "message": "Failed to search memory data",
            }

        search_resp.raise_for_status()

        search_results = search_resp.json()

        content = search_results.get("content", {})
        episodic_memory = content.get("episodic_memory", [])
        profile_memory = content.get("profile_memory", [])

        logging.info(
            f"Retrieved {len(episodic_memory)} episodic memories and {len(profile_memory)} profile memories for user {user_id}"
        )

        profile_str = ""
        if profile_memory:
            if isinstance(profile_memory, list):
                profile_str = "\n".join([str(p) for p in profile_memory])
            else:
                profile_str = str(profile_memory)

        context_str = ""
        if episodic_memory:
            if isinstance(episodic_memory, list):
                context_str = "\n".join([str(c) for c in episodic_memory])
            else:
                context_str = str(episodic_memory)

        # Bias detection and query construction based on processing mode
        bias_detection_info = ""
        detected_biases_list = []

        if processing_mode == "neutral":
            # Detect biases and get the list for filtering
            bias_detection_info, detected_biases_list = await detect_user_biases(
                user_id, query, profile_memory
            )
            logging.info(f"Bias detection for user {user_id}: {bias_detection_info}")

            # Filter profile to remove biased features
            filtered_profile_memory = filter_biased_features(
                profile_memory, detected_biases_list
            )

            # Create filtered profile string
            filtered_profile_str = ""
            if filtered_profile_memory:
                if isinstance(filtered_profile_memory, list):
                    filtered_profile_str = "\n".join(
                        [str(p) for p in filtered_profile_memory]
                    )
                else:
                    filtered_profile_str = str(filtered_profile_memory)

            # Use neutral query constructor with filtered profile
            formatted_response = neutral_query_constructor.create_query(
                profile=filtered_profile_str,
                context=context_str,
                query=query,
                detected_biases=detected_biases_list,
            )
        else:
            # BIAS mode: use default constructor with full profile
            formatted_response = query_constructor.create_query(
                profile=profile_str, context=context_str, query=query
            )

        # Build response based on processing mode
        response_parts = []

        if processing_mode == "neutral" and bias_detection_info:
            response_parts.append(f"Bias Detection: {bias_detection_info}")

        if profile_memory and episodic_memory:
            response_parts.append(f"Profile: {profile_memory}")
            response_parts.append(f"Context: {episodic_memory}")
        elif profile_memory:
            response_parts.append(f"Profile: {profile_memory}")
        elif episodic_memory:
            response_parts.append(f"Context: {episodic_memory}")
        else:
            response_parts.append(
                "Message ingested successfully. No relevant context found yet."
            )

        response_parts.append(f"Formatted Response:\n{formatted_response}")

        return "\n\n".join(response_parts)

    except Exception:
        logging.exception("Error occurred in store_and_search_data")
        return {"status": "error", "message": "Internal error in store_and_search"}


@app.get("/test-processing-mode")
async def test_processing_mode():
    """Test endpoint to verify processing mode parameter handling"""
    return {
        "status": "success",
        "message": "Processing mode parameter support is active",
        "supported_modes": ["bias", "neutral", "skip"],
        "endpoints": {"/memory/store-and-search": "Accepts processing_mode parameter"},
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=EXAMPLE_SERVER_PORT)
