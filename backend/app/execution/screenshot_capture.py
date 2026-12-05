from datetime import datetime

from playwright.async_api import Page

from app.models.schemas import ScreenshotArtifact
from app.persistence.storage import save_screenshot


async def capture_screenshot(page: Page, name: str, step_id: str) -> ScreenshotArtifact | None:
    try:
        captured_at = datetime.now()
        filename = f"{name}_{captured_at.strftime('%Y%m%d_%H%M%S')}.png"
        file_path = await save_screenshot(await page.screenshot(), filename)
        print(f"[Screenshot] Captured: {file_path}")
        return ScreenshotArtifact(
            artifact_id=f"screenshot_{name}",
            step_id=step_id,
            file_path=file_path,
            captured_at=captured_at
        )
    except Exception as e:
        print(f"[Screenshot] Capture failed for {name}: {e}")
        return None
