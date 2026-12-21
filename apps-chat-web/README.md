# apps-chat-web

Open-Source React-App: Chat-Oberfläche für gegründete Antworten auf PROM-Daten. Anmeldung über MSAL oder lokalen Dev-Login.

Die App läuft auf Port **3000** und spricht die Chat-Routen der Backend-API (`apps-api`) an.

## Lizenz

Dieses Projekt steht unter der [Apache License 2.0](LICENSE): freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

## Lokal starten

```powershell
npm install
npm run dev
```

Setzen Sie `VITE_API_BASE_URL` auf die API (zum Beispiel `http://localhost:8080`). Mit `VITE_AUTH_MODE=dev` genügt der Button **Dev Login** (Bearer `dev-token`). Für MSAL brauchen Sie außerdem `VITE_TENANT_ID`, `VITE_CLIENT_ID`, `VITE_API_SCOPE` und `VITE_REDIRECT_URI`.

## Tests

```powershell
npm test
npm run typecheck
```

## Docker

```powershell
docker build -t apps-chat-web .
docker run -p 3000:80 `
  -e API_BASE_URL=http://host.docker.internal:8080 `
  -e AUTH_MODE=dev `
  apps-chat-web
```

Zur Laufzeit schreibt der Container die Konfiguration nach `/config.js` (`window.__ENV__`).

## Verwandte Repositories

- `apps-api` (Backend / RAG)
- `apps-patient-web`, `apps-settings-web`
