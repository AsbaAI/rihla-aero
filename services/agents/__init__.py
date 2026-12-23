"""Point d'entrée sans import du serveur MCP ni de l'application FastAPI."""
from .feed import FeedError, load_dataset
from .router import answer

__all__ = ["FeedError", "load_dataset", "answer"]
