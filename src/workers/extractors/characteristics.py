from langchain_core.prompts import ChatPromptTemplate

from src.services.base import BaseLLMClient
from src.workers.extractors.models import Characteristic


class CharacteristicExtractor(BaseLLMClient):
    """
    Extracts main characteristics from product information using LLM.
    """

    system = """
        Extract the main characteristics from the following product information.
        Format each characteristic as a key-value pair.
        
        Product Information: {product_info}
        
        Main Characteristics:
    """

    prompt = """
        {product_info}
    """

    prompt_template = ChatPromptTemplate(
        [("system", system), ("user", prompt)],
    )

    async def extract(self, product_info: str, response_format: Characteristic) -> Characteristic:
        """
        Extract main characteristics from product information.

        Args:
            product_info: The product information text

        Returns:
            A dictionary of extracted characteristics
        """
        characteristics = await self.acall_llm(
            self.prompt_template.format(product_info=product_info),
            response_format=response_format,
        )
        return characteristics
