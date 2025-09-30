import json
import re
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from loguru import logger

from src.services.base import BaseLLMClient


class TextGenerator(BaseLLMClient):
    """Generates SEO-friendly titles and descriptions for products using an LLM"""

    system_prompt = """
You are an expert copywriter specializing in creating compelling and SEO-friendly titles and descriptions for products
 listed on online marketplaces. Your goal is to maximize visibility and click-through rate.

Input details provided:
- Product Specifications: {specs}
- Target Audience: {audience}
- Target Marketplaces: {marketplaces}

Instructions:
1.  **Title:** Create a concise, informative, and keyword-rich title (ideally under 70 characters). Include the main product name and 1-2 key features or benefits.
2.  **Description:** Write a persuasive description (around 150-200 words).
    - Start with a strong hook highlighting the main benefit or solving a customer problem.
    - Elaborate on key features and specifications from the input.
    - Mention the target audience if relevant.
    - Incorporate keywords naturally.
    - Include a call to action if appropriate (e.g., "Upgrade your setup today!").
    - Adapt tone slightly if specific marketplaces are mentioned (e.g., more professional for B2B, more casual for Etsy).

Output Format:
Provide the output as a JSON object with two keys: "title" and "description".
Example:
{{
  "title": "Example Product - Feature A & Feature B",
  "description": "This is an example description..."
}}
"""

    user_prompt = """
Generate the title and description based on the provided product details.
Product Specifications: {specs_json}
Target Audience: {audience_str}
Target Marketplaces: {marketplaces_str}
"""

    prompt_template = ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            ("user", user_prompt),
        ]
    )

    async def generate(
        self,
        specs: dict[str, Any],
        audience: str | None,
        marketplaces: str | list[str],
    ) -> tuple[str, str]:
        """
        Generates an SEO title and description.

        Args:
            specs: Dictionary of product specifications.
            audience: Target audience description.
            marketplaces: List of target marketplace names.

        Returns:
            A tuple containing the generated (title, description).
        """
        audience_str = audience or "General consumers"
        marketplaces_str = ", ".join(marketplaces) if marketplaces else "Various online platforms"
        specs_json = json.dumps(specs, indent=2)  # Pretty print for better LLM readability

        prompt_value = self.prompt_template.format(
            specs=specs_json,  # Pass JSON string to system prompt for context
            audience=audience_str,
            marketplaces=marketplaces_str,
            specs_json=specs_json,  # Pass again to user prompt if needed, or simplify
            audience_str=audience_str,
            marketplaces_str=marketplaces_str,
        )

        try:
            raw_response = await self.acall_llm(prompt_value)
            json_match = re.search(r"\{.*\}", raw_response, re.DOTALL)
            if not json_match:
                raise ValueError("LLM did not return a valid JSON object.")
            response_dict = json.loads(json_match.group(0))

            title = response_dict.get("title", "Generated Product Title")
            description = response_dict.get("description", "Generated product description.")

            if not title or not description:
                print("Warning: LLM response missing title or description.")

            return title, description

        except json.JSONDecodeError as e:
            logger.info(f"Error decoding LLM JSON response: {e}\nRaw response: {raw_response}")
            return "Error Generating Title", "Error generating description due to LLM response format issue."
        except Exception as e:
            logger.info(f"Error during text generation LLM call: {e}")
            return "Error Generating Title", f"Error generating description: {e}"
