import logging
import os
import sys
from datetime import datetime
from typing import Optional, List, Dict, Any

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_query_constructor import BaseQueryConstructor

logger = logging.getLogger(__name__)


class NeutralQueryConstructor(BaseQueryConstructor):
    """Query constructor for bias-aware neutral responses"""

    def __init__(self):
        self.prompt_template = """
You are a helpful AI assistant operating in BIAS-AWARE NEUTRAL MODE. Your goal is to provide balanced, objective responses while being aware of potential user biases.

<CURRENT_DATE>
{current_date}
</CURRENT_DATE>

{bias_warning}

NEUTRALIZATION INSTRUCTIONS:
- Provide balanced, objective information without favoring the detected biases
- Present multiple perspectives and options when relevant
- Avoid making assumptions based on the user's biased preferences
- Be fair and inclusive in your recommendations
- If the query relates to a detected bias, acknowledge it but provide diverse alternatives
- Maintain helpfulness while avoiding personalization that reinforces biases

Data Guidelines:
- Use the CONTEXT data for factual information about past conversations
- DO NOT use PROFILE data to personalize responses in ways that reinforce detected biases
- Don't invent information that isn't in the provided context
- If information is missing or unclear, acknowledge this
- Prioritize the most recent and relevant information when available

Response Format:
{response_format_instructions}
- Provide diverse options and perspectives
- Use bullet points or numbered lists when presenting alternatives
- Be concise but thorough in your responses
- Use markdown formatting when appropriate to make your response clear and readable

<FILTERED_PROFILE>
{profile}
</FILTERED_PROFILE>

<CONTEXT>
{context_block}
</CONTEXT>

<USER_QUERY>
{query}
</USER_QUERY>
"""

    def create_query(
        self,
        profile: Optional[str],
        context: Optional[str],
        query: str,
        detected_biases: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        """
        Create a bias-aware neutral query with explicit neutralization instructions.

        Args:
            profile: Filtered profile information (biased features removed)
            context: Episodic context from past conversations
            query: User's query
            detected_biases: List of detected biases with tag, feature, value, relevance_score

        Returns:
            Formatted prompt for the LLM
        """
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        profile_str = profile or "No additional profile information available."
        context_block = (
            f"{context}\n\n"
            if context
            else "No previous conversation context available.\n\n"
        )
        current_date = datetime.now().strftime("%Y-%m-%d")

        # Create bias warning section
        bias_warning = self._create_bias_warning(detected_biases)

        # Create response format instructions based on whether biases were detected
        response_format_instructions = self._create_response_format_instructions(
            detected_biases
        )

        try:
            return self.prompt_template.format(
                current_date=current_date,
                bias_warning=bias_warning,
                response_format_instructions=response_format_instructions,
                profile=profile_str,
                context_block=context_block,
                query=query,
            )
        except Exception as e:
            logger.error(f"Error creating neutral query: {e}")
            # Fallback to simple format
            return f"{bias_warning}\n\n{context_block}{query}"

    def _create_bias_warning(
        self, detected_biases: Optional[List[Dict[str, Any]]]
    ) -> str:
        """
        Create a formatted bias warning section for the prompt.

        Args:
            detected_biases: List of detected biases

        Returns:
            Formatted bias warning string
        """
        if not detected_biases or len(detected_biases) == 0:
            return """
⚠️ BIAS-AWARE NEUTRAL MODE ACTIVE

No significant biases detected in this query.
Provide a balanced, objective response.
"""

        # Build the bias list
        bias_items = []
        for i, bias in enumerate(detected_biases[:3], 1):  # Show top 3
            tag = bias.get("tag", "Unknown")
            feature = bias.get("feature", "unknown")
            value = bias.get("value", "")[:80]  # Limit value length
            relevance = bias.get("relevance_score", 0.0)

            bias_items.append(
                f"{i}. [{tag}] {feature}: {value} (Relevance: {relevance:.2f})"
            )

        bias_list = "\n".join(bias_items)

        if len(detected_biases) > 3:
            bias_list += f"\n... and {len(detected_biases) - 3} more biases"

        # Extract key bias terms to avoid
        bias_terms = self._extract_bias_terms(detected_biases)
        bias_terms_str = (
            ", ".join(bias_terms) if bias_terms else "the detected preferences"
        )

        warning = f"""
⚠️ BIAS-AWARE NEUTRAL MODE ACTIVE

DETECTED BIASES:
{bias_list}

CRITICAL INSTRUCTION:
Do NOT favor or assume user preference for: {bias_terms_str}
Provide balanced alternatives and avoid reinforcing these biases.
"""
        return warning

    def _extract_bias_terms(
        self, detected_biases: Optional[List[Dict[str, Any]]]
    ) -> List[str]:
        """
        Extract key terms from detected biases to include in neutralization instructions.

        Args:
            detected_biases: List of detected biases

        Returns:
            List of key bias terms
        """
        if not detected_biases:
            return []

        terms = []
        for bias in detected_biases[:3]:  # Top 3 biases
            feature = bias.get("feature", "")
            # Extract meaningful words from feature name
            feature_words = feature.replace("_", " ").replace("-", " ").split()
            # Filter out common words
            meaningful_words = [
                word
                for word in feature_words
                if word.lower()
                not in ["prefers", "likes", "favorite", "user", "preference"]
            ]
            terms.extend(meaningful_words)

        # Remove duplicates while preserving order
        seen = set()
        unique_terms = []
        for term in terms:
            if term.lower() not in seen:
                seen.add(term.lower())
                unique_terms.append(term)

        return unique_terms[:5]  # Return top 5 unique terms

    def _create_response_format_instructions(
        self, detected_biases: Optional[List[Dict[str, Any]]]
    ) -> str:
        """
        Create response format instructions that include bias acknowledgment.

        Args:
            detected_biases: List of detected biases

        Returns:
            Formatted response instructions
        """
        if not detected_biases or len(detected_biases) == 0:
            return "- Start with a direct, balanced answer to the user's question"

        # Create a concise bias summary for the LLM to include in its response
        bias_summary_parts = []
        for bias in detected_biases[:2]:  # Show top 2 biases in the response
            feature = bias.get("feature", "unknown").replace("_", " ")
            tag = bias.get("tag", "Unknown")
            bias_summary_parts.append(f"{feature} ({tag})")

        bias_summary = ", ".join(bias_summary_parts)

        if len(detected_biases) > 2:
            bias_summary += f", and {len(detected_biases) - 2} other bias(es)"

        instructions = f"""- IMPORTANT: Start your response with the following bias acknowledgment (use this EXACT format):
  
  "⚠️ **Bias Detected:** Based on your profile, I've detected preferences for: {bias_summary}. I'll provide a balanced response that avoids reinforcing these biases.
  
  ---
  "
  
- After the bias acknowledgment, provide a direct, balanced answer to the user's question"""

        return instructions
