from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

MAX_HTML_BYTES = 2 * 1024 * 1024
MAX_VIEWPORTS = 4
MAX_TIMEOUT_MS = 30_000


class PreviewError(RuntimeError):
    """Raised when isolated browser preview processing fails."""


@dataclass(frozen=True, slots=True)
class Viewport:
    name: str
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class PreviewResult:
    screenshot: Path
    width: int
    height: int
    horizontal_overflow: bool
    blocked_assets: tuple[str, ...]
    missing_images: int
    script_ran: bool = False
    script_execution_enabled: bool = False


def _launch_isolated_browser(browser_type):
    return browser_type.launch(chromium_sandbox=True)


def render_previews(
    html: str,
    output_dir: Path,
    *,
    viewports: tuple[Viewport, ...] = (Viewport("desktop", 1440, 900), Viewport("mobile", 390, 844)),
    timeout_ms: int = 15_000,
) -> dict[str, PreviewResult]:
    if len(html.encode("utf-8")) > MAX_HTML_BYTES:
        raise PreviewError(f"HTML exceeds size limit of {MAX_HTML_BYTES} bytes")
    if not viewports or len(viewports) > MAX_VIEWPORTS:
        raise PreviewError(f"Configure between 1 and {MAX_VIEWPORTS} viewports")
    if timeout_ms < 1 or timeout_ms > MAX_TIMEOUT_MS:
        raise PreviewError(f"Timeout must be between 1 and {MAX_TIMEOUT_MS} milliseconds")
    if any(not viewport.name.replace("-", "").isalnum() or not (1 <= viewport.width <= 3840 and 1 <= viewport.height <= 2160) for viewport in viewports):
        raise PreviewError("Viewport names or dimensions are invalid")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, PreviewResult] = {}
    try:
        with sync_playwright() as playwright:
            browser = _launch_isolated_browser(playwright.chromium)
            try:
                for viewport in viewports:
                    blocked_assets: list[str] = []
                    context = browser.new_context(
                        viewport={"width": viewport.width, "height": viewport.height},
                        device_scale_factor=1,
                        java_script_enabled=False,
                        service_workers="block",
                        accept_downloads=False,
                    )
                    try:
                        def deny_request(route, request) -> None:
                            if request.resource_type in {"image", "stylesheet", "font", "media", "script"}:
                                blocked_assets.append(request.url)
                            route.abort()

                        context.route("**/*", deny_request)
                        page = context.new_page()
                        page.set_default_timeout(timeout_ms)
                        page.set_default_navigation_timeout(timeout_ms)
                        page.set_content(html, wait_until="domcontentloaded", timeout=timeout_ms)
                        metrics = page.evaluate("""() => ({
                          documentWidth: Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0),
                          missingImages: Array.from(document.images).filter(image => !image.complete || image.naturalWidth === 0).length,
                          fileAssets: Array.from(document.querySelectorAll('img[src], source[src], video[poster], audio[src], link[rel~="stylesheet"][href], script[src]'))
                            .map(element => element.getAttribute('src') || element.getAttribute('poster') || element.getAttribute('href'))
                            .filter(value => value && value.toLowerCase().startsWith('file:')),
                          scriptRan: document.body ? document.body.dataset.scriptRan === "yes" : false
                        })""")
                        blocked_assets.extend(metrics["fileAssets"])
                        blocked_assets = list(dict.fromkeys(blocked_assets))
                        target = output_dir / f"{viewport.name}.png"
                        page.screenshot(path=str(target), type="png", full_page=False, timeout=timeout_ms)
                        results[viewport.name] = PreviewResult(
                            screenshot=target,
                            width=viewport.width,
                            height=viewport.height,
                            horizontal_overflow=metrics["documentWidth"] > viewport.width,
                            blocked_assets=tuple(blocked_assets),
                            missing_images=metrics["missingImages"],
                            script_ran=metrics["scriptRan"],
                        )
                    finally:
                        context.close()
            finally:
                browser.close()
    except (PlaywrightError, OSError) as exc:
        raise PreviewError(f"Isolated browser rendering failed: {exc}") from exc
    return results
