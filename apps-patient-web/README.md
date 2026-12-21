# apps-patient-web

Open-Source React-App: Klinik-Oberfläche für Patientenerfassung, Messzeitpunkte, Auswertungen und RAG-Chat. Anmeldung über MSAL (oder Dev-Login).

Die App läuft auf Port **3002** und spricht Graph-, Admin- und Chat-Routen der Backend-API (`apps-api`) an. Sie greift nicht direkt auf die Datenbank zu.

## Lizenz

Dieses Projekt steht unter der [Apache License 2.0](LICENSE): freie Nutzung, Änderung und Weitergabe (auch kommerziell), unter den Bedingungen der Lizenz („AS IS“, ohne Gewähr).

## Was die App tut

Unter `/` sehen Sie die Patientenliste mit Suche und Statusfilter. Unter `/neu` legen Sie einen Patienten an. Die Akte unter `/:id` zeigt Wellen, Sessions, PDF-Berichte und Medikamente. Unter `/chat` stellen Fachpersonen Fragen zu PROM-Daten (Markdown-Antworten, klickbare PDF-Quellen). Unter `/admin/messzeitpunkte` pflegen Sie den Wellenplan. Unter `/admin/gruppen` liegt die Gruppen-Liste; Details und Bearbeitung erreichen Sie über „Öffnen“ bzw. `/admin/gruppen/:id`. Therapien haben einen eigenen Menüpunkt unter `/admin/therapien`.

Deeplinks zur Umfrage öffnen die Survey-App unter `/s/{uuid}` auf Port 3003. Auth-Variablen entsprechen den übrigen Fach-Apps (siehe Compose/K8s-Configs).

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
docker build -t apps-patient-web .
docker run -p 3002:80 `
  -e API_BASE_URL=http://host.docker.internal:8080 `
  -e AUTH_MODE=dev `
  apps-patient-web
```

## Verwandte Repositories

- `apps-api` (Backend)
- `apps-survey-web` (Patienten-Umfrage)
- `apps-chat-web`, `apps-settings-web`
