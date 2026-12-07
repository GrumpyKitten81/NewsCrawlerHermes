# macOS

Use `scripts/render_service.py --platform macos ...` to generate a LaunchAgent plist.
Use absolute app, configuration, and log paths. Create the log directory in advance.
Copy the file to `~/Library/LaunchAgents/com.local.newscrawler.plist`.

```sh
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.local.newscrawler.plist
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.local.newscrawler.plist
```

A LaunchAgent runs in the user context. Login-independent operation requires a
separately configured LaunchDaemon and a suitable Strata runtime. Sleep/Wake
and restart must be tested together with the model server. The local
bundle is not signed/notarized; regular distribution requires its own
signing decision. Preserve user data when removing the plist.
