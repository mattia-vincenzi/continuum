# Start here — prompt per il tuo coding agent

Apri Codex CLI o Claude Code nella root di questo repository e incolla:

> Agisci come lead engineer di Continuum. Leggi AGENTS.md, README.md, docs/DEVELOPMENT_STATE.md e tutta la documentazione rilevante. L'obiettivo è un MVP personale macOS CLI che permetta di usare Codex e Claude tramite login ufficiale, cambiare modello e riprendere esattamente il lavoro operativo al cambio di provider, anche quando il primo termina la quota.
>
> Questo repository contiene una foundation: non ricominciarla da zero senza motivo. Prima esegui uv sync, uv run pytest, uv run ruff check ., uv run mypy src e uv run continuum doctor. Registra eventuali errori di ambiente e versioni osservate. Verifica le CLI REALMENTE installate con la documentazione ufficiale, in particolare streaming, session IDs, quote, permessi, credenziali e costi.
>
> Inizia da M0 in docs/ROADMAP.md, definisci in docs/PROVIDER_DISCOVERY.md i contratti effettivi e scegli il trasporto più semplice che conservi interazione e approvazioni. Costruisci una sessione di sviluppo reale end-to-end con prompt ripetuti e handoff bidirezionale, facendo prima un adapter con fixture e poi l'altro. Non inventare eventi. Non utilizzare modalità pericolose, access token copiati dai provider, relay di terzi o API a pagamento senza consenso. Non promettere parità dello stato interno dei modelli.
>
> Usa la working directory reale, un solo agente scrivente alla volta, un journal persistito prima di riconoscere ogni evento, checkpoint non distruttivi, handoff ricostruibile anche a quota esaurita. Non rilanciare alla cieca un comando potenzialmente non idempotente. Preserva le istruzioni già esistenti nei progetti. Mantieni il pannello TUI semplice e coerente con docs/DESIGN_SYSTEM.md.
>
> Procedi in incrementi verificabili: documenta, scrivi test, implementa, esegui test e aggiorna docs/DEVELOPMENT_STATE.md. Non fermarti a un piano: implementa il primo incremento dopo la discovery, salvo blocker di autenticazione, costi, sicurezza o permessi. Segnala esplicitamente cosa è implementato, simulato, non ancora verificato e il prossimo task. Non richiedere approvazione per decisioni minori; chiedila per cambi sostanziali allo stack, alla sicurezza o ai costi.

## Prima task

Completare M0 (verifica contratti e autenticazione) e rendere verde la foundation sul Mac dell'utente; successivamente implementare il primo adapter reale in sola interazione controllata, con test e fixture sanitizzate.
