from fastapi import APIRouter

from app.api.v1.endpoints import admin, auth, bookings, services, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(services.router)
api_router.include_router(bookings.router)
api_router.include_router(admin.router)
api_router.include_router(users.router)
