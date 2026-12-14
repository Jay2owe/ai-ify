"""ai-ify: embed a subscription-backed AI agent inside any app.

Install name ``ai-ify``, import name ``aiify``. Importing this package starts
nothing: no port, no agent process, no web routes.

    from aiify import Agent, Profile, When, Launch
"""
__version__ = "0.5.6"

__all__ = ["__version__", "Agent", "Profile", "When", "Launch", "Turn", "Answer", "AgentReply", "Policy",
           "MessageHub", "ImageFile"]


def __getattr__(name):
    if name == "ImageFile":
        from .protocol import ImageFile
        return ImageFile
    if name == 'MessageHub':
        from .messaging import MessageHub
        return MessageHub
    if name == "Agent":
        from .agent import Agent
        return Agent
    if name in ("Profile", "When", "Launch", "Turn", "Answer", "AgentReply"):
        from . import profile
        return getattr(profile, name)
    if name == "Policy":
        from .policy import Policy
        return Policy
    raise AttributeError(f"module 'aiify' has no attribute {name!r}")


def demo_data():
    """Return fresh rows from the offline sample-selection tutorial."""
    return [{"id": 1, "name": "M01", "genotype": "WT", "included": True},
                     {"id": 2, "name": "M02", "genotype": "APP", "included": True},
                     {"id": 3, "name": "M03", "genotype": "APP", "included": False}]

__all__.append("demo_data")
