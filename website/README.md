# Projektseite – Blitztext Linux

Statische Produktwebsite für [Blitztext Linux](https://github.com/TimInTech/blitztext-linux),
veröffentlicht über GitHub Pages unter `https://timintech.github.io/blitztext-linux/`.

Dieser Ordner enthält **ausschließlich die Website**. Die Desktop-App liegt in
`app/` im selben Repository. Die Website ist eigenständig baubar – sie hat keine
Build- oder Laufzeitabhängigkeit zum App-Code.

## Stack

- [Astro](https://astro.build/) mit statischer Ausgabe (`output: 'static'`)
- TypeScript (strict), reines CSS, minimales Vanilla-JS (Mobile-Navigation, Copy-Buttons)
- Keine externen CDN-Ressourcen, keine Webfonts, keine Analytics, keine Cookies

## Voraussetzungen

- Node.js ≥ 22.23.4
- npm ≥ 10.8.2

## Entwicklung

```bash
cd website
npm ci            # Abhängigkeiten installieren (nutzt package-lock.json)
npm run dev       # Entwicklungsserver (http://localhost:4321)
npm run check     # Astro-/TypeScript-Prüfung
npm run build     # Produktionsbuild → website/dist/
npm run preview   # gebauten Stand lokal ansehen
```

Der Produktionsbuild landet in **`website/dist/`** und ist für die Auslieferung
unter dem GitHub-Pages-Unterpfad **`/blitztext-linux/`** gebaut
(`base: '/blitztext-linux'` in `astro.config.mjs`).

## Seiten

Alle Routen werden unter dem Unterpfad `/blitztext-linux/` ausgeliefert.

| Route | Inhalt |
| :--- | :--- |
| `/blitztext-linux/` | Deutsche Startseite |
| `/blitztext-linux/en/` | Englische Startseite |
| `/blitztext-linux/404.html` | Fehlerseite |

Impressum und Datenschutzhinweise werden **nicht** als Website-Seiten
ausgeliefert. Die Inhalte liegen als begleitende Dokumentation in
[`docs/rechtliches/`](docs/rechtliches/README.md).

## Herkunft der Blitztext-Assets

Logo, Screenshots und Tray-Icons in `public/brand/`, `public/screenshots/` und
`public/images/` stammen unverändert bzw. verlustfrei optimiert aus dem
App-Teil dieses Repositories (Stand: Single-Panel-Widget):

- `public/brand/` ← `app/assets/logo-mark*.svg`
- `public/screenshots/` ist die einzige Quelle für alle Screenshots und Demo-Videos.
  Die README (`README.md`, `README.de.md`) verlinkt dieselben Dateien.
- `public/images/og-*.png` sind statische Dateien (kein Generator mehr).

Die Screenshots werden mit
`PYTHONPATH=. QT_QPA_PLATFORM=offscreen .venv/bin/python scripts/_make_screenshots.py`
direkt nach `website/public/screenshots/` geschrieben.

## Deployment

Gehostet wird **ausschließlich über GitHub Pages** (Project Page) unter:

`https://timintech.github.io/blitztext-linux/`

Es wird **keine Custom Domain** verwendet – es gibt keine `CNAME`-Datei und
keine DNS-Konfiguration.

- Deployment über GitHub Actions, Workflow `.github/workflows/website-pages.yml`
  (Trigger: Push auf `main` mit Änderungen unter `website/`, oder manueller
  `workflow_dispatch`). Der Produktionsbuild in `website/dist/` wird als
  Pages-Artefakt veröffentlicht.
- Die App-CI `.github/workflows/blitztext-linux-ci.yml` prüft weiterhin nur den
  App-Code.
- Die Schreibrechte `pages: write` / `id-token: write` gelten ausschließlich für
  den Deploy-Job; Build und Workflow-Ebene laufen mit `contents: read`.
- Die eigentliche **Aktivierung von GitHub Pages** (Settings → Pages → Source:
  *GitHub Actions*) erfolgt manuell und ist nicht Teil dieses Repos.
