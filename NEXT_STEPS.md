# Nächste Schritte – SDUI

## Welle 2b – sdui-ha

- [ ] PR „Release-Workflows P2“ prüfen; Merge separat. Danach P3 (Owner im Browser): Rulesets `release-tags`/`main-protection`, Variable `R`, Deploy-Key, Actions-Einstellungen prüfen; dann P4 Probelauf.

- [ ] PR „Paketvorbereitung U7k-1c“ prüfen; Merge separat. Danach U7k-2 (Release-Workflow, R3, eigene Freigabe).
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
