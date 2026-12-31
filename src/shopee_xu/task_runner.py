"""Selectors are heuristic; Shopee may change UI. Update selectors in _find_task_items if tasks are not detected."""

"""Run simple Shopee coin tasks that do not involve purchase or payment."""

import logging

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page

from .coin_claimer import CaptchaDetected, ensure_not_challenged
from .stealth import human_delay

COIN_URL = "https://shopee.vn/shopee-coins"
logger = logging.getLogger("shopee_xu.task_runner")


def run_daily_tasks(page: Page) -> dict[str, list[str]]:
    """Attempt visible, simple tasks and report done, skipped, and failed items."""
    result: dict[str, list[str]] = {
        "done": [],
        "skipped": [],
        "failed": [],
    }

    page.goto(COIN_URL, wait_until="domcontentloaded", timeout=30_000)
    ensure_not_challenged(page)

    task_items = _find_task_items(page)
    if not task_items:
        logger.warning("No task area or task items were found.")
        return result

    for item in task_items:
        try:
            title = item.inner_text(timeout=2_000)[:200].strip()
            normalized = title.casefold()

            if not title:
                result["skipped"].append("(untitled task)")
                continue
            if "đã hoàn thành" in normalized or "đã nhận" in normalized:
                result["skipped"].append(title)
                continue

            action_text = next(
                (
                    label
                    for label in ("Làm nhiệm vụ", "Đi")
                    if label.casefold() in normalized
                ),
                None,
            )
            if action_text is None:
                result["skipped"].append(title)
                logger.info("Skipped unrecognized task: %s", title)
                continue

            button = item.get_by_role(
                "button",
                name=action_text,
                exact=False,
            ).first
            if not button.is_visible(timeout=1_000) or not button.is_enabled():
                result["skipped"].append(title)
                continue

            human_delay(1_000, 3_000)
            old_url = page.url

            try:
                with page.expect_navigation(
                    wait_until="domcontentloaded",
                    timeout=5_000,
                ):
                    button.click(timeout=5_000)
            except PlaywrightError:
                # The action was already clicked; do not click it again.
                page.wait_for_timeout(5_000)

            ensure_not_challenged(page)
            result["done"].append(title)

            if page.url != old_url and page.url != COIN_URL:
                page.goto(COIN_URL, wait_until="domcontentloaded", timeout=30_000)
                ensure_not_challenged(page)

        except CaptchaDetected:
            raise
        except Exception:
            logger.exception("Failed while processing task: %s", title[:200])
            result["failed"].append(title[:200])

            if page.url != COIN_URL:
                try:
                    page.goto(
                        COIN_URL,
                        wait_until="domcontentloaded",
                        timeout=30_000,
                    )
                    ensure_not_challenged(page)
                except CaptchaDetected:
                    raise
                except Exception:
                    logger.exception("Could not return to the task list.")

    logger.info(
        "Daily tasks finished: %d done, %d skipped, %d failed.",
        len(result["done"]),
        len(result["skipped"]),
        len(result["failed"]),
    )
    return result


def _find_task_items(page: Page) -> list[Locator]:
    """Find likely task cards using text and container heuristics."""
    found: list[Locator] = []
    seen: set[str] = set()
    task_markers = (
        "Đã hoàn thành",
        "Đã nhận",
        "Làm nhiệm vụ",
        "Đi",
    )

    # Try to locate a task section first. A missing heading is not an error.
    section_found = False
    candidates = (
        page.get_by_text("Nhiệm vụ", exact=False),
        page.get_by_role("heading", name="Nhiệm vụ"),
    )
    for candidate in candidates:
        try:
            if candidate.first.is_visible(timeout=700):
                section_found = True
                break
        except PlaywrightError:
            continue

    if not section_found:
        try:
            page.get_by_text("Nhiệm vụ", exact=False).first.scroll_into_view_if_needed(
                timeout=1_000
            )
            section_found = page.get_by_text(
                "Nhiệm vụ", exact=False
            ).first.is_visible(timeout=700)
        except PlaywrightError:
            section_found = False

    if not section_found:
        return found

    for marker in task_markers:
        locator = page.locator("div").filter(has_text=marker)
        try:
            count = min(locator.count(), 100)
        except PlaywrightError:
            continue

        for index in range(count):
            item = locator.nth(index)
            try:
                text = item.inner_text(timeout=500).strip()
            except PlaywrightError:
                continue

            # Avoid selecting huge ancestor containers that bundle many tasks.
            if not text or len(text) > 500:
                continue
            key = text[:200].casefold()
            if key not in seen:
                seen.add(key)
                found.append(item)

    return found
