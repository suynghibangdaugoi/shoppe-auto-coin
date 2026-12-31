"""Shopee Xu automation package."""

from .auth import SessionInvalid, load_session, login_and_save_session
from .coin_claimer import (
    CaptchaDetected,
    ClaimStatus,
    PageState,
    claim_daily_coins,
    ensure_not_challenged,
)
from .stealth import apply_stealth, human_delay
from .task_runner import run_daily_tasks
from .utils import retry, setup_logging

__all__ = [
    "SessionInvalid",
    "load_session",
    "login_and_save_session",
    "CaptchaDetected",
    "ClaimStatus",
    "PageState",
    "claim_daily_coins",
    "ensure_not_challenged",
    "apply_stealth",
    "human_delay",
    "run_daily_tasks",
    "retry",
    "setup_logging",
]
