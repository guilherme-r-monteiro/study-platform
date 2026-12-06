from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[2] / "plugin-kit"
CONTRACTS_DIR = KIT_ROOT / "contracts"
TEMPLATES_DIR = KIT_ROOT / "templates"
REPORT_FILE_NAME = "check-report.json"
MANIFEST_FILE_NAME = "plugin.json"
