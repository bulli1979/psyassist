# PsyAssist-Stack vom USB-Stick

Dieses Verzeichnis enthält den Quellcode für den lokalen Docker-Stack (ohne `node_modules` / `.venv`).

## Am Quell-PC (kopieren)

Im Repo:

```powershell
# Stick z. B. unter E:\
.\scripts\copy-to-usb.ps1 -Destination E:\

# Mit Auth-Env (compose.env) und optional Docker-Images:
.\scripts\copy-to-usb.ps1 -Destination E:\ -IncludeSecrets -IncludeDockerImages
```

Ergebnis typischerweise:

```text
E:\psyassist\                  ← Projekt
E:\psyassist\install-from-stick.ps1
E:\psyassist\STICK-README.md
E:\STICK-README.md
E:\prom-images.tar          ← nur mit -IncludeDockerImages
```

## Am Ziel-PC (neu installieren)

1. Docker Desktop starten  
2. Ollama installieren/starten und Modelle laden:

```powershell
ollama pull qwen3-embedding:4b
ollama pull qwen2.5:latest
```

3. Vom Stick installieren:

```powershell
E:\psyassist\install-from-stick.ps1 -Target D:\dev\git\privat\Studium\psyassist
```

Optional Images vom Stick laden:

```powershell
E:\psyassist\install-from-stick.ps1 -Target D:\dev\git\privat\Studium\psyassist -LoadDockerImages
```

Ohne Secrets auf dem Stick legt das Skript `configs\compose.env` aus dem Example an und öffnet Notepad — Tenant- und Client-IDs eintragen.

4. Stack prüfen: http://localhost:8080/health  
5. In Settings die Survey-App-Sessions erneut in die Vector-DB importieren (bzw. CSV nur bei Migration). Docker-Volume mit Patientendaten kommt nicht vom Stick.

## Was nicht auf dem Stick liegt

| Weggelassen | Grund |
|---|---|
| `node_modules`, `.venv` | Werden in Images / lokal neu erzeugt |
| Docker-Volume `prom_data` | Patientendaten/PDFs/Index — Import am Ziel wiederholen |
| Ollama-Modelle | Liegen auf dem Host, nicht im Repo |

Ausführlicher Ablauf Chat/RAG/Import: `docs\chat-rag.md`
