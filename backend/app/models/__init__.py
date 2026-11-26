"""Models package — imports all ORM models so Alembic can discover them."""
from app.models.user import User  # noqa: F401
from app.models.household import (  # noqa: F401
    Household, HouseholdMember, SavedPlace, HomeDevice, MobilityProfile
)
from app.models.air import (  # noqa: F401
    DataSource, Station, AirReading, AirForecast, WeatherReading
)
from app.models.guidance import GuidanceDocument, GuidanceChunk  # noqa: F401
from app.models.plan import (  # noqa: F401
    ImpactParameter, ActionCatalog, Plan, PlanItem, ImpactLog,
    AlertSubscription, Conversation, Message,
    CommunityGroup, CommunityGroupMember, CommunityAction,
)

__all__ = [
    "User",
    "Household", "HouseholdMember", "SavedPlace", "HomeDevice", "MobilityProfile",
    "DataSource", "Station", "AirReading", "AirForecast", "WeatherReading",
    "GuidanceDocument", "GuidanceChunk",
    "ImpactParameter", "ActionCatalog", "Plan", "PlanItem", "ImpactLog",
    "AlertSubscription", "Conversation", "Message",
    "CommunityGroup", "CommunityGroupMember", "CommunityAction",
]

