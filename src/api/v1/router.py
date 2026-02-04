from fastapi import APIRouter

from src.api.v1 import auth, notes

router = APIRouter(prefix="/api/v1")

router.include_router(auth.router)
router.include_router(notes.router)
