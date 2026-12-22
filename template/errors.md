# Errori del progetto

Formato di ogni voce:

```markdown
## Titolo breve
- Meccanismo: <file o funzione del controllo o del codice da cui nasce l'errore>
- Cosa è successo:
- Causa:
- Correzione proposta:
- Stato: aperto
```

Stati: `aperto`, `da correggere` (dalla seconda occorrenza dello stesso meccanismo, o subito se c'è un danno), `corretto`, `accettato` (con il rimando al tradeoff). Le ripetizioni si aggiungono alla voce della stessa causa come «Ripetizione <data>». Le voci `corretto` senza condizioni passano in `errors-archivio.md`.
