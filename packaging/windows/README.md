# Windows

Create a WinSW configuration with `scripts/render_service.py --platform windows ...`
`newscrawler-local.xml`. Provide a deliberately chosen, verified
[WinSW release](https://github.com/winsw/winsw/releases) as `newscrawler-local.exe`
(next to this XML, separated from the app bundle of the same name).
The XML refers to the absolute program path in the app bundle. Check the service account,
secret file permissions and Strata reachability before installation.

In an administrative console in the WinSW directory:

```powershell
.
ewscrawler-local.exe install
.
ewscrawler-local.exe start
.
ewscrawler-local.exe stop
.
ewscrawler-local.exe uninstall
```

A WinSW service is a real Windows service; do not register any CLI directly
via `sc create`. The native app and Hermes should use the same user/
data concept. WSL has its own network/path context and must not
use the same SQLite file in parallel. Verify restart/recovery and paths with spaces
on the target system; uninstallation preserves user data.
