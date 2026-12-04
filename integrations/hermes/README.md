# Hermes-Integration (P6, noch nicht implementiert)

Hier entstehen der lokale CLI-Skill und `newscrawler_job.py`. Noch keine
installierbare Integration, kein aktiver Zeitplan und kein ausführbarer Wrapper.

Der spätere Wrapper startet die App ohne Shell, validiert JSON/Exit-Codes,
normalisiert Exit 20 und bleibt ohne neuen Digest still. Prozessdeadline und
kontrolliertes Beenden müssen geprüft sein. Hermes erhält nur freigegebene
Secret-Referenzen und bewertet Artikel nicht erneut.

Voraussetzungen und Abnahme: Konzept Abschnitt 12 sowie `docs/ROADMAP.md`.
