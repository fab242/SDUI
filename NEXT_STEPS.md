# Nächste Schritte – SDUI

## Welle 2b – sdui-ha

- [x] Release-Werkzeuge, Workflows und Paketvorbereitung sind in main (PR #13–#15); Schutz P3 ist eingerichtet (Rulesets, Deploy-Key, Tag-Probe).
- [x] P4: Release `v1.0.14` signiert und veröffentlicht (2026-11-17).
- [x] Bridge-/Planer-Eintrag, Coordinator und HA-App-Ausführer sind eingerichtet; HA-Pilot am 2026-11-18: `check` ok, `install` 1.0.14 scheitert am Supervisor-Build (Digest-Pin in `build.yaml`).
- [x] Buildfix 1.0.15 (PR #18) gemergt, Testbuild auf Unraid, Release `v1.0.15` signiert, Pilot install → rollback → install auf dem Yellow bestanden (2026-11-18). Live: 1.0.15.
- [ ] Altes Draft-Release (v1.0.14, nur Manifest-Kopien) verwerfen (Eigentümer, Browser).
- [ ] HA-Langzeittoken und App-Passwörter von sdui-ha rotieren (früher offengelegt; HA-Live, eigene Freigabe).

- [ ] Korrektur-PR für die Abbildung des laufenden HA-Stands 1.0.13 prüfen; Merge separat entscheiden.
- [ ] PR „personenbezogene Standardwerte entfernen“ prüfen; Merge separat. Danach vor dem Update der App die sechs ID-Optionen in HA eintragen (HA-Live, eigene Freigabe; Werte nicht in GitHub).
- [ ] Personenbezogene Werte in `sdui.env.example`, `termine-chat` und `vertretungsplan` prüfen (eigene Teilprojekte, eigener Auftrag).
- [x] HA-Host: doppelte Ordner bereinigt (nach `/share` verschoben, 2026-11-18), `auto_update` der App aus. Löschen der verschobenen Kopien ist eine eigene Freigabe.
- Für diesen Quellenabgleich sind keine weiteren Testläufe, Builds, Releases oder HA-Installationen beauftragt.

## Bisherige Aufgaben

- [ ] Diesen Onboarding-PR prüfen und bei Zustimmung mergen.
- [ ] Reale fachliche Ziele und Rahmenbedingungen in `PROJECT.md` ergänzen.
- [ ] Bestätigten Arbeitsstand aus vorhandenen Issues, Tests und Dokumentation in `STATUS.md` ergänzen.
- [ ] Eine kleine Änderung von ChatGPT/Codex über Branch/PR verifizieren.
- [ ] Eine kleine Änderung von Claude/Claude Code über Branch/PR verifizieren.
- [ ] Nach Merge die aktuellen GitHub-Inhalte in beiden KI-Systemen erneut lesen.
- [ ] termine-chat 1.2.0 in HA einspielen (gesonderte Live-Freigabe): HA-Helfer `input_button.termine_chat_testnachricht` anlegen, Button in der SDUI-Ansicht ergänzen, WhatsApp-Testgruppe anlegen und ihre ID als Test-Chat-ID eintragen.
