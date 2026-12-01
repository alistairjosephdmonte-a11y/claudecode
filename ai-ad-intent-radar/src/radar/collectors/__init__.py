from .base import Collector, SourceUnavailable
from .freelancer import FreelancerCollector
from .hackernews import HackerNewsCollector
from .jobboards import RemoteOKCollector, RemotiveCollector
from .reddit import RedditCollector

REGISTRY: dict[str, type[Collector]] = {
    "reddit": RedditCollector,
    "freelancer": FreelancerCollector,
    "hackernews": HackerNewsCollector,
    "remoteok": RemoteOKCollector,
    "remotive": RemotiveCollector,
}

__all__ = ["REGISTRY", "Collector", "SourceUnavailable"]
