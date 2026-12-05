# Sicherheitsmeldungen

Bitte Sicherheitsprobleme über ein
[GitHub Issue](https://github.com/GrumpyKitten81/NewsCrawlerHermes/issues/new)
melden. GitHub Issues sind nach Veröffentlichung des Repositorys öffentlich.

Beschreibe die betroffene Version, die Auswirkungen und Schritte zur Reproduktion
mit synthetischen Daten. Keine API-Schlüssel, Passwörter, persönlichen Profile,
Datenbanken oder unbereinigten Logs anhängen. Bei sensiblen Details zunächst nur
eine bereinigte Zusammenfassung veröffentlichen und die Abstimmung im Issue abwarten.
Es gibt derzeit keine zugesicherte Reaktionsfrist oder feste Supportdauer.

## Sicherer Betrieb

- Zugangsdaten ausschließlich über explizit konfigurierte Secret-Quellen verwenden.
- Lokale Profile, Daten, Backups und Konfigurationen nicht in Git übernehmen.
- SMTP nur bewusst aktivieren; unklare Mailannahme vor einem Retry klären.
- Das lokale Strata-Modell separat aktuell halten; es gibt keinen Cloud-Fallback.
- Updates und Sicherheitswarnungen für Python-Abhängigkeiten beachten.
