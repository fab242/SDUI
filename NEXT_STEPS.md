# Nächste Schritte – SDUI

- [ ] Diesen Onboarding-PR prüfen und bei Zustimmung mergen.
- [ ] Reale fachliche Ziele und Rahmenbedingungen in `PROJECT.md` ergänzen.
- [ ] Bestätigten Arbeitsstand aus vorhandenen Issues, Tests und Dokumentation in `STATUS.md` ergänzen.
- [ ] Eine kleine Änderung von ChatGPT/Codex über Branch/PR verifizieren.
- [ ] Eine kleine Änderung von Claude/Claude Code über Branch/PR verifizieren.
- [ ] Nach Merge die aktuellen GitHub-Inhalte in beiden KI-Systemen erneut lesen.
- [ ] termine-chat: Historienfix in die produktive HA-App `local_termine_chat` übernehmen (gesonderte Live-Freigabe). Die HA-App 1.1.2 weicht vom Repo-Stand ab (Statussensor, `resend_all_now`); ihr Quellcode ist nicht im Repository und sollte ergänzt werden.
- [ ] termine-chat: Relevanz-Regex im Repo-Stand prüfen. `r"\\b..."` ist doppelt maskiert und erkennt Wortgrenzen nicht; Tests/Abgaben würden mit diesem Stand nicht gesendet.
- [ ] termine-chat: Nach dem Einspielen einen Lauf im Dry Run ohne Testversand starten, damit nicht mehr in der Historie stehende Termine stumm als gesendet markiert werden; erst danach live schalten.
