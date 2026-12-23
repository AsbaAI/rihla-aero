"""Point d'entrée sans import du serveur MCP ni de l'application FastAPI."""
from .feed import FeedError, display_flights, load_dataset
from .router import answer

__all__ = ["FeedError", "display_flights", "load_dataset", "answer"]
