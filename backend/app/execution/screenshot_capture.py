from datetime import datetime
from pathlib import Path

from playwright.async_api import Page

from app.models.schemas import ScreenshotArtifact

SCREENSHOTS_DIR = Path("screenshots")
SCREENSHOTS_DIR.mkdir(exist_ok=True)


async def capture_screenshot(page: Page, name: str, step_id: str) -> ScreenshotArtifact | None:
    try:
        captured_at = datetime.now()
        filename = f"{name}_{captured_at.strftime('%Y%m%d_%H%M%S')}.png"
        filepath = SCREENSHOTS_DIR / filename
        await page.screenshot(path=str(filepath))
        print(f"[Screenshot] Captured: {filepath}")
        return ScreenshotArtifact(
            artifact_id=f"screenshot_{name}",
            step_id=step_id,
            file_path=str(filepath),
            captured_at=captured_at
        )
    except Exception as e:
        print(f"[Screenshot] Capture failed for {name}: {e}")
        return None
