from pathlib import Path

from mailproof.preview import Viewport, _launch_isolated_browser, render_previews


def test_browser_launch_requires_chromium_sandbox():
    class BrowserTypeStub:
        def launch(self, **kwargs):
            self.kwargs = kwargs
            return "browser"

    browser_type = BrowserTypeStub()

    assert _launch_isolated_browser(browser_type) == "browser"
    assert browser_type.kwargs["chromium_sandbox"] is True


def test_render_previews_isolate_uploaded_html_and_report_overflow(tmp_path: Path):
    html = '''<!doctype html><html><body style="width:1200px">
    <script>document.body.dataset.scriptRan = "yes"</script>
    <img src="http://127.0.0.1:9/never-fetch.png" alt="broken">
    <img src="file:///etc/hosts" alt="local-file"></body></html>'''

    previews = render_previews(
        html,
        tmp_path,
        viewports=(Viewport("desktop", 1280, 900), Viewport("mobile", 390, 844)),
        timeout_ms=10_000,
    )

    assert set(previews) == {"desktop", "mobile"}
    assert previews["desktop"].screenshot.exists()
    assert previews["mobile"].screenshot.exists()
    assert previews["desktop"].horizontal_overflow is False
    assert previews["mobile"].horizontal_overflow is True
    assert previews["mobile"].blocked_assets == (
        "http://127.0.0.1:9/never-fetch.png",
        "file:///etc/hosts",
    )
    assert previews["mobile"].missing_images == 2
    assert previews["mobile"].script_execution_enabled is False
    assert previews["mobile"].script_ran is False
