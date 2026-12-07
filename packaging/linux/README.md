# Linux

Use `scripts/render_service.py --platform linux ...` to generate a systemd user unit.
Copy the file to `~/.config/systemd/user/newscrawler-local.service`, then:

```sh
systemctl --user daemon-reload
systemctl --user enable --now newscrawler-local
journalctl --user -u newscrawler-local -f
systemctl --user stop newscrawler-local
```

Operation without login requires deliberately configured user lingering and an also
available Strata instance. System services under their own service account must be configured separately.
Verify upgrade/rollback and data permissions according to the runbook.
Uninstallation: stop/disable the service, remove the unit, and run daemon-reload;
preserve user data separately. Release minimum distribution/glibc requirements per bundle.
