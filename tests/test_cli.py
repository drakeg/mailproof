import json
from pathlib import Path

from mailproof.cli import main

FIXTURE = Path(__file__).parent / "fixtures" / "spring-road-trip-sale.eml"


def test_cli_assessment_outputs_json_and_browser_preview(tmp_path: Path, capsys):
    code = main([
        "assess",
        "--eml", str(FIXTURE),
        "--expected-footer", "Summit Trail RV",
        "--require-unsubscribe",
        "--preview-dir", str(tmp_path / "previews"),
        "--json",
    ])

    output = json.loads(capsys.readouterr().out)
    assert code == 1
    assert output["subject"].startswith("Your next road trip")
    assert output["rendering_method"].startswith("Chromium browser rendering")
    assert Path(output["previews"]["desktop"]["screenshot"]).is_file()
    assert "unresolved_placeholder" in {finding["code"] for finding in output["findings"]}


def test_cli_accepts_configurable_preview_viewports(tmp_path: Path, capsys):
    html = tmp_path / "draft.html"
    html.write_text("<html lang='en'><body><p>Draft</p></body></html>", encoding="utf-8")
    code = main([
        "preview", "--html", str(html), "--output-dir", str(tmp_path / "out"),
        "--viewport", "tablet:768x1024", "--json",
    ])

    output = json.loads(capsys.readouterr().out)
    assert code == 0
    assert set(output["previews"]) == {"tablet"}
    assert output["previews"]["tablet"]["viewport"] == {"width": 768, "height": 1024}


def test_cli_reports_processing_failure_without_traceback(capsys):
    code = main(["assess", "--eml", "/missing/private-message.eml", "--json"])

    assert code == 2
    assert "error" in capsys.readouterr().err
