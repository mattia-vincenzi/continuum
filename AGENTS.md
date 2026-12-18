# CONTINUUM — Master project instructions

## Missione e priorità

Continuum è una CLI locale, macOS-first, che rende una sessione di coding indipendente da provider e modello. **The project owns the memory, not the agent.** L'utente deve lavorare con Codex CLI e Claude Code, cambiare provider manualmente o in caso di limite accertato, scegliere il modello e riprendere lo stesso task nella stessa working tree. Primo obiettivo: MVP personale, non un prodotto enterprise.

- Software, comandi, codice e interfaccia in inglese. Comunicare con Mattia in italiano.
- Progetto originale da zero: non forkare né copiare componenti di orchestatori esistenti. Studio di documentazione pubblica consentito; riuso di codice solo previa approvazione e verifica licenze.
- macOS Apple Silicon prioritario, Intel se compatibile; niente GUI desktop, cloud obbligatorio, Docker, account alternativo o integrazione IDE nell'MVP.
- Stack: Python 3.12+, uv, Typer, Rich, sqlite3, Markdown, JSONL, TOML, Git, subprocess/asyncio, PTY solo se necessario, pytest, Ruff, mypy. uv tool per installazione iniziale; Homebrew post-MVP.
- Usare esclusivamente meccanismi ufficiali dei provider; nessun aggiramento quote, estrazione credenziali, acquisto crediti automatico o passaggio non autorizzato a API fatturate.
- Implementare funzionalità P0 prima di P1/P2. Non inventare API, flag, reset, modelli o indicatori.

## Prima di lavorare

1. Leggere README.md, START_HERE.md, docs/DEVELOPMENT_STATE.md.
2. Leggere docs/PRODUCT_SPEC.md, docs/MVP.md, docs/ARCHITECTURE.md, docs/SECURITY.md, docs/PROVIDER_DISCOVERY.md e docs/DESIGN_SYSTEM.md secondo il task.
3. Controllare Git status, versione Python, uv, versioni CLI ed eventuali test.
4. Scegliere la prima attività non completata in docs/ROADMAP.md. Registrare dipendenze e blocchi.

## Regole di implementazione

- Adapter separati dal core; typed interfaces, affidabilità prima delle animazioni. Build small, test small.
- SQLite è fonte primaria dello stato strutturato; Markdown/JSONL proiezioni o esportazioni, aggiornate in modo atomico e rigenerabili.
- Persistenza incrementale dell'input dell'utente e degli eventi normalizzati; identificativi stabili e replay idempotente. Nessun affidamento su un ultimo prompt al provider che ha esaurito la quota.
- Sessioni native distinte; un ID logico Continuum; associare provider, modello, session ID nativo, revisione dell'handoff e watermark degli eventi. Non riaprire una sessione nativa obsoleta senza fornirle i delta mancanti.
- Conservare working tree reale, stesse modifiche non committate, task, stato, comandi/test, errori, decisioni e prossimo passo. Il nuovo agente verifica il repository.
- Non promettere trasferimento del ragionamento privato o del contesto interno. Stato sconosciuto è UNKNOWN, non 0%.
- Switch sicuro: persist → stop/join → checkpoint → seleziona → avvia → handoff → registra. Un lock per working tree, esclusione dei processi discendenti, niente overlap.
- Se il turno è interrotto, distinguere pending da uncertain. Mai rieseguire ciecamente operazioni non idempotenti.
- Credenziali e auth gestite dalle CLI native. Preservare permessi e approvazioni. Non abilitare flag di bypass; fail closed se non è verificabile l'assenza di fatturazione alternativa.
- Condivisione cross-provider del contesto esplicita, limitata e configurabile. Dati locali privati, redaction best effort, no raw secret logs predefiniti. Non inviare tutta la cronologia.
- Nessun reset, stash, commit, push o scrittura a configurazioni globali senza consenso. Non sovrascrivere AGENTS.md/CLAUDE.md dei repository gestiti.

## Interfaccia e workflow

CLI con menu Rich in modalità TTY, comandi espliciti in modalità script. Mostrare progetto, sessione, provider/modello, stato task, quote se realmente disponibili e ultima azione. Non avviare chiamate remote all'apertura del menu. Il passaggio deve riprendere il lavoro senza rispiegare il task. Consultare docs/DESIGN_SYSTEM.md.

## Test e Definition of Done

Ogni funzionalità deve avere test, gestione errori, documentazione, verifica sicurezza e status aggiornato. Fixture esplicitamente simulate, sanitizzate, niente sessioni reali nei test unitari. Testare entrambi i sensi dello switch, crash e due limiti simultanei. Testare le CLI reali su macOS solo con autorizzazione, evitando costi. Mai dichiarare verificato ciò che è simulato.

Prima di terminare, aggiornare docs/DEVELOPMENT_STATE.md con attività terminate, file modificati, comandi e risultati dei test, limitazioni, decisioni, prossimo task concreto. Non cambiare architettura, sicurezza, costi o scope senza consenso. Se il tool sarà pubblicato, chiedere prima la licenza del progetto e verificare quelle delle dipendenze.

**Prima funzionante, poi elegante, poi scalabile.**
