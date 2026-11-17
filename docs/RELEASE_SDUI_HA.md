# Signierter Release sdui-ha (Release Contract v1)

Stand 2026-11-17: Werkzeuge, Workflows und Schutz sind eingerichtet (Ruleset `release-tags` mit Deploy-Key-Bypass, Ruleset `main-protection` mit Pflicht-Check `release-tools`); erster signierter Release **`v1.0.14`** ist veröffentlicht (Workflow-Lauf #1, Assets ZIP, `release-manifest.json`, `release-manifest.sigstore.json`). Installation in Home Assistant ist ein eigener Schritt.

Herkunft: abgeleitet aus `fab242/spotify-flex` (512b8d5), dort aus `fab242/Delivery`. Angepasst wurden Repository, Paketquelle, Zielart (`ha_app`), Dateinamen, Freigabe-Domäne und Zweck. Signatur- und Freigabeprüfung sind unverändert.

## Bestandteile
- `release_tools/`, `tests_release/` – Offline-Werkzeuge und Tests (ZIP bauen, Freigabe-Nutzlast, Manifest, Freigabe- und Signaturprüfung).
- `.github/workflows/sdui-ha-release.yml` – nur `workflow_dispatch` auf einem Tag `v<MAJOR.MINOR.PATCH>`; Jobs `snapshot`, `authorize`, `sign` (einziger Job mit OIDC), `verify`.
- `.github/workflows/release-checks.yml` – Offline-Tests bei jedem Pull Request (kein Pfadfilter; Check `release-tools`).
- `requirements-release-signing.lock` – hash-gepinnte Wheels, byteidentisch zur Vorlage.
- `sdui-ha/tools/build_package.py` – lokales Prüf- und Paketskript.

## Artefakte
- `sdui-ha-<version>.zip`: nur `config.yaml`, `build.yaml`, `Dockerfile`, `bootstrap.py`, `app/**/*.py` aus `sdui-ha/home-assistant-addon/` (committete Git-Objekte des Tags), deterministisch.
- `release-manifest.json` (Ziel `ha_app`, Mindestversion HA 2026.11.0, `restart_required: true`, `rollback.supported: false`, `requires_backup: true`) und `release-manifest.sigstore.json`.
- Tag, Version in `config.yaml` müssen übereinstimmen.

## Identität (für Bridge-Policy)
`repository = fab242/SDUI`, `workflow = .github/workflows/sdui-ha-release.yml`, `event = workflow_dispatch`, Ref `refs/tags/v<version>`, Projektschlüssel `sdui-ha`.

## Einschränkung
Tags `v<semver>` gelten für **sdui-ha**. Weitere Apps aus diesem Repository (`termine-chat`, `vertretungsplan`, `waha`) brauchen vor einem Release eine eigene Entscheidung.

## Ablauf
Siehe `docs/RELEASE_CHECKLIST.md` im Repository `fab242/MCP` (Tag über Deploy-Key, Draft-Release im Browser, Freigabe mit `release_approve.py`, Lauf auf dem Tag, Veröffentlichung). Der Tag muss nach dem Merge der Workflows gesetzt werden, weil der Workflow im Tag-Commit enthalten sein muss. Öffentlicher Sigstore-Eintrag nur mit der Eingabe `I_AUTHORIZE_PUBLIC_SIGSTORE_LOG` nach gesonderter Zustimmung.
