# configs

Dieser Ordner hält geteilte Beispiel- und lokale Konfigurationen. Hier liegt kein Anwendungscode. Secrets gehören nicht ins Repository.

`api.example.yaml` und `api.local.example.yaml` beschreiben Storage und Auth-Platzhalter der API. `api.docker.yaml` ist die Variante für Docker Compose. `patient.example.yaml` und `survey.example.yaml` betreffen die jeweiligen Web-Apps. `ingest.example.yaml` und `ingest.docker.yaml` steuern den Ingest-Worker. `compose.example.env` enthält die Compose-Umgebung (Tenant, Client-IDs und ähnliche Werte); lokal kopieren Sie sie nach `compose.env`.

Die Kubernetes-API- und Ingest-Configs liegen bewusst unter `../deploy/kubernetes/` (Kustomize darf nur Dateien unterhalb des Manifest-Baums einbinden). Siehe `../deploy/kubernetes/README.md`.

Dateien wie `*.local.yaml` und `compose.env` sind gitignored. Leiten Sie sie von den `*.example.*`-Vorlagen ab.

Strategien und Auth sind in `../APP_PLAN.md` erklärt. Den Stack starten Sie über `../deploy/README.md`.
