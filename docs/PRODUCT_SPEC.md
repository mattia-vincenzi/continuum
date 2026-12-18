# Product specification — Continuum

## Utente e problema

Mattia sviluppa su macOS con Codex e Claude Code, usando gli abbonamenti già disponibili. Le finestre e i limiti possono essere diversi; oggi un'interruzione richiede ricostruire il contesto altrove. Continuum conserva il lavoro dentro il progetto; il provider è intercambiabile.

## Flusso P0

1. `cd project && continuum`: avvio o ripresa della sessione logica; pannello con stato, preferenze e ultimo task.
2. Start/resume: apertura dell'esperienza interattiva di coding con il provider e modello selezionati.
3. Ogni input e risultato disponibile viene salvato in modo progressivo. Il nuovo obiettivo non cancella la cronologia.
4. L'utente può cambiare modello o provider fra turni; al limite confermato il router salva e passa automaticamente all'altro provider se consentito e disponibile.
5. Il nuovo agente riceve un handoff mirato, legge il repository e continua dall'ultimo passo verificabile.
6. Ritorno al primo provider quando disponibile: includere i delta prodotti dall'altro. Quando entrambi sono bloccati, pausa e ripresa esplicita.
7. Riavvio dopo chiusura del terminale, mantenendo identificativo Continuum, task e cronologia.

## Requisiti P0

| ID | Funzione | Risultato osservabile |
|---|---|---|
| R01 | Init, doctor, installazione | Un comando globale su Mac; errori espliciti se prerequisiti mancanti |
| R02 | Sessione persistente | Stessa sessione logica dopo riavvio e switch |
| R03 | Adapter Codex/Claude | Invocazione CLI ufficiale, autenticazione nativa, permessi preservati |
| R04 | Modello per provider | ID stringa configurabile, default nativo senza elenco fisso |
| R05 | Handoff | Obiettivo, lavoro fatto, file, decisioni, errori, test e prossimo passo |
| R06 | Storico | Input e output osservabili, eventi normalizzati e timestamp; duplicati esclusi |
| R07 | Switch manuale | Codex→Claude→Codex nello stesso working tree |
| R08 | Fallback automatico | Solo al limite riconosciuto; al massimo un tentativo per candidato e poi pausa |
| R09 | Crash/recovery | Eventi già persistiti, task uncertain se necessario, niente replay cieco |
| R10 | Privacy e safety | Opt-in esplicito all'handoff cross-provider; nessun override di auth/permessi/costi |
| R11 | Interfaccia | Pannello di gestione, prompt interattivo oppure UX nativa verificata, comandi scriptabili |
| R12 | Esclusione | Un solo agente scrivente, verificato anche alla chiusura del padre |

## Stato di una sessione

idle → starting → active → handoff_pending → switching → active.
In caso di errore: paused_quota / blocked_auth / blocked_approval / interrupted_uncertain / failed. Non considerare "completed" un turno interrotto.

## Confini del MVP

Se le CLI non espongono una modalità interattiva strutturata completa preservando le approvazioni, il primo MVP può essere una shell Continuum a turni con prompt e progressi; nessun emulatore di terminale completo richiesto. La stabilità del passaggio conta più della parità visiva con le TUI native. Verificare che un cambio a metà turno sia sicuro; se non è possibile fermarlo, non avviare l'altro agente.

P1: quote live, soglia preventiva configurabile, routing adattivo e dashboard avanzata; P2: altri agenti e piattaforme.
