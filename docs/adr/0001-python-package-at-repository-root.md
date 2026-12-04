# ADR 0001: Eigenständiges Python-Paket im Repository-Root

- Status: angenommen für das Grundgerüst
- Datum: 2026-12-05

## Kontext

Das Ursprungskonzept empfiehlt `local_app/`, um einen bestehenden Azure-Pfad im
gleichen Repository unberührt zu lassen. Dieses Repository enthält ausschließlich
das Konzept; Altcode und Cloud-Deployment liegen nicht vor.

## Entscheidung

`pyproject.toml` und `uv.lock` liegen im Root, der installierbare Code unter
`src/newscrawler_local/`. Konsolenbefehl und Importname folgen dem Konzept.
Python 3.12 ist die initiale Basis; Tests für weitere Python-Versionen werden in
CI getrennt ausgeführt. SQLite, Strata und die beiden Betriebsmodi bleiben wie
geplant. Es wird keine Weboberfläche und kein Container vorausgesetzt.

## Konsequenzen

Ein Installationspfad, ein Lockfile und ein gemeinsamer Qualitätsworkflow genügen.
Es wird kein leerer Azure-Bereich angelegt. Eine spätere Übernahme des Altbestands
geschieht gezielt und ohne Cloud-Abhängigkeiten im lokalen Standardpaket.
Das Originalkonzept bleibt unverändert unter `docs/concept/` erhalten.
