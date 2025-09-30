from typing import Any

from PIL import Image

from src.services.base import BaseLLMClient


class BackgroundGenerator(BaseLLMClient):
    """
    Generates attractive backgrounds for products using LLM guidance.
    """

    async def generate_background_description(
        self,
        product_type: str,
        characteristics: dict[str, Any],
        style_preference: str | None,
        target_audience: str | None,
    ) -> str:
        """
        Generate a description of an appropriate background for the product.

        Args:
            product_type: The type of product
            characteristics: The extracted product characteristics
            style_preference: Optional style preference (e.g., "minimalist", "tech")
            target_audience: Optional target audience description

        Returns:
            A description of the background to generate
        """
        style_text = (
            f"Style Preference: {style_preference}"
            if style_preference
            else "Style Preference: minimalist and professional"
        )
        audience_text = f"Target Audience: {target_audience}" if target_audience else ""

        prompt = f"""
        Create a description for a background image for the following product:
        
        Product Type: {product_type}
        Product Characteristics: {characteristics}
        {style_text}
        {audience_text}
        
        The background should:
        1. Be attractive to increase purchase likelihood
        2. Not be too bright or distracting
        3. Allow the product to be the center of attention
        4. Match the specified style preference
        5. Appeal to the target audience if specified
        
        Describe the background in detail (colors, patterns, style):
        """

        response = await self.acall_llm(prompt)
        return response

    async def generate_background(self, width: int, height: int, description: str) -> Image.Image:
        """
        Generate a background image based on the description.

        Args:
            width: The width of the background
            height: The height of the background
            description: The description of the background

        Returns:
            A PIL Image object containing the generated background
        """
        background = await self.generate_background_image(width, height, description)

        return background
