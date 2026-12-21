# apps-survey-web

Open-Source React-App: mobile Umfrage für Patienten. Kein MSAL-Login — Zugang über Messzeitpunkt-Code oder Session-Deeplink.

Die App lauscht lokal auf Port **3003** und spricht die Survey-Routen der Backend-API (`apps-api`) an.

## Lizenz

Dieses Projekt steht unter der [Apache License 2.0](LICENSE): freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

## Was die App tut

Auf der Startseite gibt der Patient den Zugangscode ein. Danach sieht er unter `/w/{code}` die noch offenen Fragebögen des Messzeitpunkts. Jeder Bogen öffnet eine Session unter `/s/{uuid}` und zeigt jeweils eine Frage. Antworten werden beim Weiter- und Zurückgehen gespeichert; am Ende schließt die Session ab und das Backend erzeugt die PDFs.

Die Fragetexte und Optionen liegen als JSON unter `public/questionnaires/`. Die API liefert in der Session nur den Dateinamen; das Frontend lädt und löst die Definition selbst auf.

## Lokal starten

```powershell
npm install
npm run dev
```

Ohne weitere Einstellung zeigt die App auf `http://localhost:8080`. Sie können die Basis-URL mit `VITE_API_BASE_URL` überschreiben.

## Tests

Unit- und Component-Tests laufen mit Vitest:

```powershell
npm test
```

Die Browser-Tests nutzen Playwright. Sie starten den Vite-Dev-Server auf Port 3003, mocken die Survey-API unter `http://localhost:8080/survey/**` und laden die echten Fragebogen-JSONs aus `public/questionnaires/`. Chromium liegt projektlokal in `.playwright-browsers/` (nicht im Docker-Image und nicht im Cursor-Sandbox-Cache). Einmalig bzw. nach Playwright-Updates:

```powershell
npm run playwright:install
npm run test:e2e
npm run test:e2e:ui
npm run test:e2e:report
```

Die Specs liegen in `e2e/`. Hilfen für API-Mock, Ausfüllen und Screenshots stehen in `e2e/helpers/`. Nach einem E2E-Lauf liegen die PNGs in `e2e/screenshots/` (die Bilder selbst sind gitignored).

## Docker

```powershell
docker build -t apps-survey-web .
docker run -p 3003:80 -e API_BASE_URL=http://host.docker.internal:8080 apps-survey-web
```

Zur Laufzeit schreibt der Container die API-URL nach `/config.js` (`window.__ENV__.API_BASE_URL`).

## Verwandte Repositories

- `apps-api` (Backend)
- `apps-patient-web` (Klinik-UI mit Deeplinks zur Umfrage)
