from datetime import datetime

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError

from app.models.enums import FailureType, RecoveryStrategy
from app.models.schemas import RecoveryAttempt
from app.streaming.event_bus import publish


FAILURE_RECOVERY_CHAINS: dict[FailureType, list[RecoveryStrategy]] = {
  FailureType.TIMEOUT: [RecoveryStrategy.WAIT_AND_RETRY, RecoveryStrategy.RELOAD_AND_RETRY],
  FailureType.ELEMENT_NOT_FOUND: [RecoveryStrategy.SCROLL_AND_RETRY, RecoveryStrategy.RELOAD_AND_RETRY],
  FailureType.STALE_ELEMENT: [RecoveryStrategy.REQUERY_LOCATOR_AND_RETRY, RecoveryStrategy.RELOAD_AND_RETRY],
  FailureType.MODAL_BLOCKED: [RecoveryStrategy.DISMISS_MODAL_AND_RETRY],
  FailureType.NAVIGATION_FAILURE: [RecoveryStrategy.NAVIGATION_RECOVERY, RecoveryStrategy.RELOAD_AND_RETRY],
  FailureType.UNKNOWN: [RecoveryStrategy.RELOAD_AND_RETRY]
}

def classify_failure(exception: Exception) -> FailureType:
    msg = str(exception).lower()
    if isinstance(exception, PlaywrightTimeoutError):
        return FailureType.TIMEOUT
    if "stale" in msg:
        return FailureType.STALE_ELEMENT
    if "modal" in msg or "overlay" in msg or "intercept" in msg:
        return FailureType.MODAL_BLOCKED
    if "navigation" in msg or "net::" in msg:
        return FailureType.NAVIGATION_FAILURE
    if "element" in msg or "locator" in msg or "visible" in msg or "not found" in msg:
        return FailureType.ELEMENT_NOT_FOUND
    return FailureType.UNKNOWN

async def _apply_strategy(page: Page, strategy: RecoveryStrategy) -> None:
    if strategy == RecoveryStrategy.WAIT_AND_RETRY:
        await page.wait_for_timeout(2000)

    elif strategy == RecoveryStrategy.SCROLL_AND_RETRY:
        await page.evaluate("window.scrollBy(0, 300)")
        await page.wait_for_timeout(1000)

    elif strategy == RecoveryStrategy.REQUERY_LOCATOR_AND_RETRY:
        await page.wait_for_timeout(2000)

    elif strategy == RecoveryStrategy.DISMISS_MODAL_AND_RETRY:
        for selector in ["button:has-text('Close')", "button:has-text('Dismiss')", "[aria-label='Close']"]:
            if await page.locator(selector).count() > 0:
                await page.locator(selector).first.click()
                await page.wait_for_timeout(500)
                break

    elif strategy == RecoveryStrategy.NAVIGATION_RECOVERY:
        await page.wait_for_load_state("networkidle", timeout=5000)

    elif strategy == RecoveryStrategy.RELOAD_AND_RETRY:
        await page.reload()
        await page.wait_for_load_state("networkidle", timeout=5000)


async def execute_recovery_chain(
        page: Page,
        action_fn,
        parameters: list,
        failure_type: FailureType,
        attempt_offset: int = 1,
        run_id: str | None = None,
) -> tuple[bool, list[RecoveryAttempt]]:
    strategies = FAILURE_RECOVERY_CHAINS.get(failure_type, [RecoveryStrategy.RELOAD_AND_RETRY])
    recovery_attempts = []

    for i, strategy in enumerate(strategies):
        started = datetime.now()
        attempt_num = attempt_offset + i

        if run_id:
            publish(run_id, {
                "type": "recovery_attempt",
                "attempt": attempt_num,
                "total": len(strategies),
                "strategy": strategy.value,
                "failure_type": failure_type.value,
            })

        try:
            print(f"\n[Recovery] Attempt {attempt_num} - strategy: {strategy.value}")
            await _apply_strategy(page, strategy)
            await action_fn(page=page, parameters=parameters)
            duration_ms = int((datetime.now() - started).total_seconds() * 1000)
            recovery_attempts.append(RecoveryAttempt(
                attempt_number=attempt_offset + i,
                failure_type=failure_type,
                strategy_used=strategy,
                success=True,
                duration_ms=duration_ms,
                timestamp=datetime.now()
            ))
            print(f"[Recovery] Success with strategy: {strategy.value}")
            return True, recovery_attempts
        except Exception as e:
            duration_ms = int((datetime.now() - started).total_seconds() * 1000)
            recovery_attempts.append(RecoveryAttempt(
                attempt_number=attempt_offset + i,
                failure_type=failure_type,
                strategy_used=strategy,
                success=False,
                duration_ms=duration_ms,
                error_message=str(e),
                timestamp=datetime.now()
            ))
            print(f"[Recovery] Failed with strategy: {strategy.value} - {str(e)}")

    return False, recovery_attempts
