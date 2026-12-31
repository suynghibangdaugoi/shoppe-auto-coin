"""Shopee Coins daily check-in flow."""

from enum import Enum

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from .stealth import human_delay

COIN_URL = "https://shopee.vn/shopee-coins"


class CaptchaDetected(RuntimeError):
    """Raised when a CAPTCHA or human verification page is detected."""


class ClaimStatus(str, Enum):
    """Result of a daily coin check-in attempt."""

    CLAIMED = "claimed"
    ALREADY_CLAIMED = "already_claimed"


class PageState(str, Enum):
    """Observed check-in state on the Shopee Coins page."""

    CLAIMABLE = "claimable"
    ALREADY_CLAIMED = "already_claimed"
    UNKNOWN = "unknown"


def claim_daily_coins(page: Page) -> ClaimStatus:
    """Claim daily coins once, or return when they were already claimed."""
    page.goto(COIN_URL, wait_until="domcontentloaded", timeout=30_000)
    ensure_not_challenged(page)

    state = _read_state(page)
    if state == PageState.ALREADY_CLAIMED:
        return ClaimStatus.ALREADY_CLAIMED
    if state != PageState.CLAIMABLE:
        raise RuntimeError("Trạng thái trang không rõ; dừng để tránh thao tác sai.")

    button = _find_claim_button(page)
    if button is None:
        raise RuntimeError(
            "Không tìm thấy nút điểm danh; giao diện có thể đã đổi."
        )

    ensure_not_challenged(page)
    human_delay(800, 2_500)
    button.click(timeout=10_000)
    ensure_not_challenged(page)

    try:
        page.get_by_text("Đã điểm danh", exact=False).wait_for(
            state="visible",
            timeout=5_000,
        )
    except PlaywrightError:
        ensure_not_challenged(page)
        page.reload(wait_until="domcontentloaded", timeout=30_000)
        ensure_not_challenged(page)

    state = _read_state(page)
    if state == PageState.ALREADY_CLAIMED:
        return ClaimStatus.CLAIMED

    raise RuntimeError(
        "Chưa xác nhận được kết quả điểm danh; không thử click lại."
    )


def _find_claim_button(page: Page):
    """Find a visible and enabled check-in button by its Vietnamese label."""
    for label in ("Điểm danh", "Nhận Xu", "Nhận xu"):
        locator = page.get_by_role("button", name=label, exact=False).first
        try:
            if locator.is_visible(timeout=700) and locator.is_enabled():
                return locator
        except PlaywrightError:
            continue
    return None


def _read_state(page: Page) -> PageState:
    """Read whether the page is claimable, already claimed, or unknown."""
    text = page.locator("body").inner_text(timeout=5_000).casefold()
    already_phrases = (
        "đã điểm danh",
        "đã nhận xu hôm nay",
        "đã nhận xu",
    )
    if any(phrase in text for phrase in already_phrases):
        return PageState.ALREADY_CLAIMED
    if _find_claim_button(page) is not None:
        return PageState.CLAIMABLE
    return PageState.UNKNOWN


def ensure_not_challenged(page: Page) -> None:
    """Raise CaptchaDetected when common verification indicators are present."""
    url = page.url.casefold()
    if "/verify" in url or "captcha" in url:
        raise CaptchaDetected(f"Phát hiện trang xác minh: {page.url}")

    try:
        frames = page.locator(
            'iframe[src*="captcha" i], iframe[title*="captcha" i]'
        )
        if frames.count() > 0:
            raise CaptchaDetected("Phát hiện iframe CAPTCHA.")
        body = page.locator("body").inner_text(timeout=2_000).casefold()
    except PlaywrightError:
        return

    indicators = (
        "captcha",
        "mã xác minh",
        "xác minh bảo mật",
        "verification",
    )
    if any(indicator in body for indicator in indicators):
        raise CaptchaDetected("Trang có dấu hiệu CAPTCHA hoặc xác minh.")
