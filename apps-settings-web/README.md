# apps-settings-web

Open-Source React-App: Admin-Oberfläche für API-Einstellungen und Ingest. Anmeldung wie bei der Chat-App (Dev-Login oder MSAL).

Die App läuft auf Port **3001** und spricht `/settings` sowie `/ingest` der Backend-API (`apps-api`) an.

## Lizenz

Dieses Projekt steht unter der [Apache License 2.0](LICENSE): freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

## Was die App tut

Sie zeigt und ändert Runtime-Einstellungen wie Storage, Embedding und Ingest-Quellen. Administratoren können CSV- oder JSON-Dateien hochladen (Migration und Demo) und einen Ingest-Lauf anstoßen – im Normalbetrieb aus der Survey-Datenbank (`local_db`), optional auch aus lokalen Dateien.

Die Auth-Variablen entsprechen denen von `apps-chat-web`.

## Lokal starten

```powershell
npm install
npm run dev
```

## Tests

```powershell
npm test
npm run typecheck
```

## Docker

```powershell
docker build -t apps-settings-web .
docker run -p 3001:80 `
  -e API_BASE_URL=http://host.docker.internal:8080 `
  -e AUTH_MODE=dev `
  apps-settings-web
```

## Verwandte Repositories

- `apps-api` (Backend)
- `apps-ingest` (optionaler Datei-Worker)
- `apps-chat-web`
