"""Models package — imports all ORM models so Alembic can discover them."""

from app.models.air import AirForecast, AirReading, DataSource, Station, WeatherReading
from app.models.guidance import GuidanceChunk, GuidanceDocument
from app.models.household import (
    HomeDevice,
    Household,
    HouseholdMember,
    MobilityProfile,
    SavedPlace,
)
from app.models.plan import (
    ActionCatalog,
    AlertSubscription,
    CommunityAction,
    CommunityGroup,
    CommunityGroupMember,
    Conversation,
    ImpactLog,
    ImpactParameter,
    Message,
    Plan,
    PlanItem,
)
from app.models.user import User

__all__ = [
    "ActionCatalog",
    "AirForecast",
    "AirReading",
    "AlertSubscription",
    "CommunityAction",
    "CommunityGroup",
    "CommunityGroupMember",
    "Conversation",
    "DataSource",
    "GuidanceChunk",
    "GuidanceDocument",
    "HomeDevice",
    "Household",
    "HouseholdMember",
    "ImpactLog",
    "ImpactParameter",
    "Message",
    "MobilityProfile",
    "Plan",
    "PlanItem",
    "SavedPlace",
    "Station",
    "User",
    "WeatherReading",
]
