from importlib import import_module
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel


class BaseLLMClient:
    """Base class for LLM service clients."""

    available_model_providers = {
        "OLLAMA": ("langchain_ollama", "ChatOllama"),
        "DEEPSEEK": ("langchain_deepseek", "ChatDeepseek"),
        "OPENAI": ("langchain_openai", "ChatOpenAI"),
    }

    def __get_chat_provider(self, provider_name: str, model: str):
        if provider_name not in self.available_model_providers:
            raise ValueError(f"Unknown provider: {provider_name}")

        module_name, class_name = self.available_model_providers[provider_name]

        try:
            module = import_module(module_name)
            chat_class = getattr(module, class_name)
            return chat_class
        except ImportError:
            raise ImportError(
                f"Модуль {module_name} не установлен.Пожалуйста, установите его командой: pip install {{module_name}}"
            )
        except AttributeError:
            raise AttributeError(f"Класс {class_name} не найден в модуле {module_name}")

    def __init__(
        self,
        model_provider: Literal["OPENAI", "DEEPSEEK", "OLLAMA"],
        model_name: str = None,
    ) -> None:
        """Initialize OpenAI-compatible client for LLM services."""
        self.client = self.__get_chat_provider(model_provider, model=model_name)

    def call_llm(
        self,
        chat: ChatPromptTemplate,
        *,
        response_format: BaseModel | None = None,
        config: dict = dict(temperature=0.1),
    ) -> str | BaseModel:
        """
        Make a call to the LLM service.

        Args:
            prompt: The user prompt to send
            system_message: The system message to set context
            temperature: Sampling temperature for LLM
            model: Optional model override (defaults to settings)

        Returns:
            Raw LLM response content
        """

        ai_response = self.client.bind_tools([response_format]).invoke(chat, config=config)

        if response_format:
            ai_response = response_format.model_construct(**ai_response.tool_calls[0]["args"])

        return ai_response.content

    async def acall_llm(
        self,
        chat: ChatPromptTemplate,
        *,
        response_format: BaseModel | None = None,
        config: dict = dict(temperature=0.1),
    ) -> str | BaseModel:
        """
        Make a call to the LLM service.

        Args:
            prompt: The user prompt to send
            system_message: The system message to set context
            temperature: Sampling temperature for LLM
            model: Optional model override (defaults to settings)

        Returns:
            Raw LLM response content
        """

        ai_response = await self.client.bind_tools([response_format]).ainvoke(chat, config=config)

        if response_format:
            ai_response = response_format.model_construct(**ai_response.tool_calls[0]["args"])

        return ai_response.content
