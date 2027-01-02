# Rule validation

The automated tests check the patterns. These steps confirm the alerts really fire in the lab.
Run everything on your own lab machine only.

## Before testing

1. In PowerShell as Administrator, turn on group auditing. It is separate from user auditing:
   ```powershell
   auditpol /set /subcategory:"Security Group Management" /success:enable /failure:enable
   ```
2. On the Wazuh server, back up the old rules, then copy in the new `local_rules.xml`:
   ```bash
   sudo cp /var/ossec/etc/rules/local_rules.xml ~/local_rules.backup.xml
   ```
3. Check the rules load, then restart the manager:
   ```bash
   sudo /var/ossec/bin/wazuh-analysisd -t && sudo systemctl restart wazuh-manager
   ```

## Test 1: encoded PowerShell, short flag (rule 100002)

```powershell
$e = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes('Write-Host "lab test"'))
powershell.exe -NoProfile -ec $e
```

Search `rule.id: 100002`. Expected: one level 12 alert.

## Test 2: new account made administrator (rules 60154 and 100003)

```powershell
# A random password, and the account is always removed at the end
$p = ConvertTo-SecureString ("Aa1!" + [guid]::NewGuid()) -AsPlainText -Force
New-LocalUser svc_backup -Password $p -ErrorAction Stop | Out-Null
try {
  Add-LocalGroupMember -SID S-1-5-32-544 -Member svc_backup
  Start-Sleep 20
} finally {
  Remove-LocalGroupMember -SID S-1-5-32-544 -Member svc_backup
  Remove-LocalUser svc_backup
}
```

Search `rule.id: (60154 or 100003)`. Do not filter on `targetUserName: svc_backup`: in a 4732
event that field holds the group name.

Expected: rule 100003 at level 14 for the addition, and rule 60154 at level 12 for the removal.

## Results

Both tests passed on January 2, 2027, with live events sent from the Windows 11 agent (HawkEye) to the Wazuh manager.

| Time (UTC) | Rule | Level | Event ID | `targetUserName` | What happened |
|---|---|---|---|---|---|
| 09:21:39.194 | 100002 | 12 | 4688 | | `powershell.exe -NoProfile -ec ...` |
| 09:23:58.472 | 60109 | 8 | 4720 | `svc_backup` | Account created |
| 09:23:58.514 | 60109 | 8 | 4722 | `svc_backup` | Account enabled |
| 09:23:58.594 | **100003** | **14** | 4732 | `Administrators` | Added to Administrators |
| 09:24:19.065 | 60154 | 12 | 4733 | `Administrators` | Removed from Administrators |

![Alerts as they fired](../screenshots/06-retest-live-alerts.png)
![Alert details](../screenshots/07-retest-alert-details.png)

The indexer and dashboard were switched off for this test because of limited memory and a slow disk. Alerts were read from the manager's own log, so the dashboard was not part of it.
