"""API v1 Router — aggregates all route modules."""
from fastapi import APIRouter

from app.api.v1 import (
    air,
    alerts,
    auth,
    community,
    household,
    impact,
    indoor,
    places,
    plans,
    privacy,
    questions,
)

router = APIRouter()

# Routes that define their own prefix in the router
router.include_router(air.router)        # prefix="/air" defined in air.py
router.include_router(alerts.router)     # prefix="/alerts" defined in alerts.py
router.include_router(community.router)  # prefix="/community" defined in community.py
router.include_router(indoor.router)     # prefix="/indoor" defined in indoor.py
router.include_router(privacy.router)    # prefix="/privacy" defined in privacy.py
router.include_router(questions.router)  # prefix="/questions" defined in questions.py

# Routes that do NOT define their own prefix
router.include_router(auth.router,      prefix="/auth",      tags=["Authentication"])
router.include_router(household.router, prefix="/household", tags=["Household"])
router.include_router(places.router,    prefix="/places",    tags=["Places"])
router.include_router(plans.router,     prefix="/plans",     tags=["Plans"])
router.include_router(impact.router,    prefix="/impact",    tags=["Impact"])
