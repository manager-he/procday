from dataclasses import dataclass
from typing import Optional

from procday.presentation.console.prompts import Prompter
from procday.presentation.console.terminal import Terminal
from procday.service.assistant.interface import AssistantInterface
from procday.service.interface import ServiceInterface


@dataclass
class ConsoleContext:
    service: ServiceInterface
    terminal: Terminal
    prompter: Prompter
    assistant: Optional[AssistantInterface] = None
