from .base import Gateway, IncomingMessage, OutgoingMessage, MessageHandler
from .cli import CLIGateway
from .telegram import TelegramGateway

__all__ = [
    "Gateway", "IncomingMessage", "OutgoingMessage", "MessageHandler",
    "CLIGateway", "TelegramGateway",
]

# SlackGateway requires slack-bolt: from agentsmith.gateways.slack import SlackGateway
