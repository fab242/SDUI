# Nächste Schritte – SDUI

## Welle 2b – sdui-ha

- [x] Release-Werkzeuge, Workflows und Paketvorbereitung sind in main (PR #13–#15); Schutz P3 ist eingerichtet (Rulesets, Deploy-Key, Tag-Probe).
- [ ] P4: Release-Lauf `v1.0.14` (Tag per Deploy-Key, Draft-Release mit ZIP, Probe `--dry-run`, Freigabe, Lauf, Veröffentlichung); jeder Schritt eigene Freigabe, öffentlicher Sigstore-Eintrag nur mit gesonderter Zustimmung.
- [ ] Danach Bridge-/Planer-Eintrag und Coordinator (U7k-3/U7k-4), erst dann Installation (HA-Live, eigene Freigabe).
- [ ] Pilot: Lauffähigkeit auf HA-Basisimage (`init: false`) mit HA-Backup und Rollback auf 1.0.13 belegen (HA-Live, eigene Freigabe).

- [ ] Korrektur-PR für die Abbildung des laufenden HA-Stands 1.0.13 prüfen; Merge separat entscheiden.
- [ ] PR „personenbezogene Standardwerte entfernen“ prüfen; Merge separat. Danach vor dem Update der App die sechs ID-Optionen in HA eintragen (HA-Live, eigene Freigabe; Werte nicht in GitHub).
- [ ] Personenbezogene Werte in `sdui.env.example`, `termine-chat` und `vertretungsplan` prüfen (eigene Teilprojekte, eigener Auftrag).
- [ ] HA-Host (eigene Freigabe): doppelten Ordner `/addons/local/sdui-ha` und alte Kopie `/addons/sdui-ha` klären, `auto_update` der App ausschalten.
- Für diesen Quellenabgleich sind keine weiteren Testläufe, Builds, Releases oder HA-Installationen beauftragt.

## Bisherige Aufgaben

- [ ] Diesen Onboarding-PR prüfen und bei Zustimmung mergen.
- [ ] Reale fachliche Ziele und Rahmenbedingungen in `PROJECT.md` ergänzen.
- [ ] Bestätigten Arbeitsstand aus vorhandenen Issues, Tests und Dokumentation in `STATUS.md` ergänzen.
- [ ] Eine kleine Änderung von ChatGPT/Codex über Branch/PR verifizieren.
- [ ] Eine kleine Änderung von Claude/Claude Code über Branch/PR verifizieren.
- [ ] Nach Merge die aktuellen GitHub-Inhalte in beiden KI-Systemen erneut lesen.
- [ ] termine-chat 1.2.0 in HA einspielen (gesonderte Live-Freigabe): HA-Helfer `input_button.termine_chat_testnachricht` anlegen, Button in der SDUI-Ansicht ergänzen, WhatsApp-Testgruppe anlegen und ihre ID als Test-Chat-ID eintragen.
