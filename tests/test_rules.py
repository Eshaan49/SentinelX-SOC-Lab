"""Check the custom rules without a Wazuh server: valid XML, and the right matches.

This tests the matching patterns only. Whether an alert really fires is
checked in the lab: see detection-rules/VALIDATION.md.
"""

from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pytest

RULES = Path(__file__).parents[1] / "detection-rules" / "local_rules.xml"
ROOT = ET.fromstring(f"<rules>{RULES.read_text(encoding='utf-8')}</rules>")
RULE = {rule.get("id"): rule for rule in ROOT.iter("rule")}
PAYLOAD = "RwBlAHQALQBQAHIAbwBjAGUAcwBzAA=="
POWERSHELL = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"


def encoded_rule_matches(command, process=POWERSHELL):
    values = {"win.eventdata.commandLine": command, "win.eventdata.newProcessName": process}
    return all(re.search(field.text, values[field.get("name")]) for field in RULE["100002"].iter("field"))


FULL = "encodedcommand"


@pytest.mark.parametrize("flag", ["ec"] + [FULL[:n] for n in range(1, len(FULL) + 1)])
def test_every_accepted_spelling_is_caught(flag):
    assert encoded_rule_matches(f"powershell.exe -NoProfile -{flag} {PAYLOAD}")
    assert encoded_rule_matches(f"powershell.exe /{flag.upper()} \"{PAYLOAD}\"")


@pytest.mark.parametrize("command", [
    "powershell.exe -ExecutionPolicy Bypass -File C:\\scripts\\backup.ps1",
    "powershell.exe -ep Bypass -File backup.ps1",
    "powershell.exe -Command Get-Content notes.txt -Encoding UTF8",
    "powershell.exe -NoExit",
])
def test_normal_powershell_is_ignored(command):
    assert not encoded_rule_matches(command)


def test_command_captured_in_the_live_lab_is_caught():
    """The exact text Wazuh recorded on 2027-01-02, including its escaped quotes."""
    command = (r'\"C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\" -NoProfile -ec '
               "VwByAGkAdABlAC0ASABvAHMAdAAgACIAbABhAGIAIAB0AGUAcwB0ACIA")
    assert encoded_rule_matches(command)


def test_other_programs_are_ignored():
    assert not encoded_rule_matches(f"tool.exe -enc {PAYLOAD}", r"C:\Tools\tool.exe")


def test_account_rule_links_creation_to_admin_group_change():
    rule = RULE["100003"]
    assert rule.findtext("if_sid") == "60154"
    assert rule.findtext("if_matched_sid") == "60109"
    assert rule.get("timeframe") == "120"


def test_rule_ids_are_in_the_custom_range():
    assert all(100000 <= int(rule_id) <= 120000 for rule_id in RULE)
