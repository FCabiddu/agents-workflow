#!/bin/bash
# Lancia la suite completa di un progetto tenendo sveglio il Mac, scrive il file di
# esito letto da chiudi-task.sh e aggiunge una riga di misura.
# Compatibile con il bash 3.2 di macOS. Uso e formati: README.md accanto a questo file.
#
# Niente "set -e": ogni passo controlla il proprio esito in modo esplicito.
set -u
set -o pipefail

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR

NL=$'\n'
TAB=$'\t'
MARCA_LOG="# suite.sh log"

# Codici di uscita dello script. Negli altri casi l'uscita è quella della suite.
E_USO=64       # argomenti sbagliati
E_WORKTREE=65  # worktree non valido o con modifiche non salvate: niente lanciato
E_PERCORSO=66  # file di esito o log rifiutato: niente lanciato, niente cancellato
E_NON_VALIDA=70 # suite verde, ma HEAD o worktree cambiati mentre girava
E_SCRITTURA=73 # non riesco a scrivere il log o il file di esito

# Soglie degli avvisi, in secondi
SOGLIA_SOSPENSIONE=30
SOGLIA_DURATA=900

uso() {
  cat <<'FINE'
Uso: suite.sh <worktree> <file-esito> -- <comando della suite...>

  <worktree>    radice di un worktree git senza modifiche non salvate
  <file-esito>  file scritto alla fine (righe "commit:" ed "exit:"); il log è <file-esito>.log
  <comando>     una sola stringa, eseguita con "bash -o pipefail -c" nella radice del
                worktree, oppure più argomenti, eseguiti così come sono

Variabile SUITE_MISURE: file TSV delle misure
(predefinito ~/projects/system-analysis/consumi/suite.tsv).
FINE
}

# A schermo si scrive solo con comandi esterni, mai con echo o printf di bash: il bash
# 3.2 tiene nel buffer ciò che non riesce a stampare (pipe chiusa, "| head") e lo
# riversa nella scrittura successiva, cioè dentro l'esito o la misura.
stampa() { /usr/bin/printf '%s\n' "$*"; }
err() { /usr/bin/printf '%s\n' "$*" >&2; }

fermo() {
  local codice="$1"
  shift
  err "STOP: $*"
  err "La suite non è stata lanciata."
  exit "$codice"
}

errore_uso() {
  err "ERRORE: $*"
  uso >&2
  exit $E_USO
}

# ---------------------------------------------------------------- argomenti

case "${1:-}" in
  -h|--help) uso; exit 0 ;;
esac
[ $# -ge 4 ] && [ "$3" = "--" ] || errore_uso "servono <worktree> <file-esito> -- <comando>"
WT_ARG="$1"
ESITO_ARG="$2"
shift 3
[ -n "$WT_ARG" ] && [ -n "$ESITO_ARG" ] || errore_uso "worktree o file di esito vuoto"
[ $# -gt 1 ] || [ -n "$1" ] || errore_uso "comando della suite vuoto"

# ---------------------------------------------------------------- stato e uscita

PID_CAFFE=""
PID_SUITE=""
LANCIO=0
ESITO="" # percorso assoluto del file di esito
TMP_ESITO=""
TMP_PMSET=""

# Vero solo per un file di esito intero: una riga "commit: <40 esadecimali>", una riga
# "exit: <numero>" e, oltre a queste, al più righe "suite-exit:" e "nota:". Un documento
# che cita quelle righe non è un esito e non si cancella.
e_un_esito() {
  [ -f "$1" ] && [ ! -L "$1" ] &&
    [ "$(LC_ALL=C tr -dc '\000' <"$1" | wc -c | tr -d ' ')" = 0 ] &&
    LC_ALL=C awk '
      /^commit: [0-9a-f]+$/ && length($0) == 48 { commit++; next }
      /^exit: [0-9]+$/ { uscita++; next }
      /^suite-exit: [0-9]+$/ || /^nota: / { next }
      { altro = 1 }
      END { exit !(commit == 1 && uscita == 1 && !altro) }' <"$1" 2>/dev/null
}

# Vero se il percorso non sta in un repository, o non è tracciato da quello che lo
# contiene. Dentro .git, o se git ls-files va in errore, è falso.
non_tracciato() {
  local cartella="${1%/*}" nome="${1##*/}"
  [ "$(git -C "${cartella:-/}" rev-parse --is-inside-work-tree 2>/dev/null)" != false ] || return 1
  git -C "${cartella:-/}" rev-parse --git-dir >/dev/null 2>&1 || return 0
  # icase: sui dischi che non distinguono le maiuscole "A.TXT" è il file "a.txt".
  git -C "${cartella:-/}" ls-files --error-unmatch -- ":(literal,icase)$nome" >/dev/null 2>&1
  [ $? -eq 1 ]
}

# Il percorso assoluto, senza cambiare cartella allo script.
risolvi_esito() {
  local cartella
  cartella="$(dirname -- "$ESITO_ARG")"
  cartella="$(cd "$cartella" 2>/dev/null && pwd -P)" || return 1
  ESITO="$cartella/$(basename -- "$ESITO_ARG")"
}

# Questa funzione, discendenti, ferma_suite e interrotto partono solo dai trap.
# shellcheck disable=SC2329
pulisci() {
  if [ -n "$PID_CAFFE" ]; then
    kill "$PID_CAFFE" 2>/dev/null
    wait "$PID_CAFFE" 2>/dev/null
    PID_CAFFE=""
  fi
  [ -z "$TMP_ESITO" ] || rm -f "$TMP_ESITO"
  [ -z "$TMP_PMSET" ] || rm -f "$TMP_PMSET"
}

# Tutti i discendenti di un processo, anche quelli che si sono dati un gruppo proprio.
# shellcheck disable=SC2329
discendenti() {
  ps -axo pid=,ppid= 2>/dev/null | awk -v radice="$1" '
    { p[NR] = $1; pp[NR] = $2 }
    END {
      visto[radice] = 1
      do {
        nuovi = 0
        for (i = 1; i <= NR; i++)
          if (visto[pp[i]] && !visto[p[i]]) { visto[p[i]] = 1; print p[i]; nuovi = 1 }
      } while (nuovi)
    }'
}

# Ferma la suite: solo il gruppo di processi creato qui e i suoi discendenti, per pid.
# Prima il segnale ricevuto, poi TERM, infine KILL.
# shellcheck disable=SC2329
ferma_suite() {
  local segnale="$1" figli p s giri vivi
  [ -n "$PID_SUITE" ] || return 0
  figli="$(discendenti "$PID_SUITE")"
  for s in "$segnale" TERM KILL; do
    kill -s "$s" -- "-$PID_SUITE" 2>/dev/null
    for p in $figli; do kill -s "$s" "$p" 2>/dev/null; done
    giri=0
    while [ "$giri" -lt 25 ]; do
      vivi=0
      kill -0 -- "-$PID_SUITE" 2>/dev/null && vivi=1
      for p in $figli; do kill -0 "$p" 2>/dev/null && vivi=1; done
      [ "$vivi" -eq 1 ] || break 2
      sleep 0.2
      giri=$((giri + 1))
    done
  done
  wait "$PID_SUITE" 2>/dev/null
}

# shellcheck disable=SC2329
interrotto() {
  local segnale="$1" codice="$2"
  trap '' INT TERM HUP QUIT PIPE
  # Il segnale può arrivare tra il lancio e la lettura del pid.
  if [ "$LANCIO" -eq 1 ] && [ -z "$PID_SUITE" ]; then PID_SUITE="${!:-}"; fi
  # Alla suite QUIT arriva come TERM: con QUIT ogni processo scriverebbe un core dump.
  if [ "$segnale" = QUIT ]; then ferma_suite TERM; else ferma_suite "$segnale"; fi
  # Vale anche prima che lo script abbia tolto l'esito vecchio.
  if [ -z "$ESITO" ]; then risolvi_esito; fi
  if [ -n "$ESITO" ] && e_un_esito "$ESITO" && non_tracciato "$ESITO"; then
    rm -f "$ESITO"
  fi
  err "STOP: interrotto ($segnale). Nessun esito scritto."
  exit "$codice"
}

trap pulisci EXIT
trap 'interrotto INT 130' INT
trap 'interrotto TERM 143' TERM
trap 'interrotto HUP 129' HUP
trap 'interrotto QUIT 131' QUIT

# ---------------------------------------------------------------- esito vecchio

# Per primo, prima dei controlli su worktree e log: qualunque cosa fermi lo script da
# qui in poi, un esito vecchio non resta.
risolvi_esito || fermo $E_PERCORSO "la cartella del file di esito non esiste: $ESITO_ARG"
LOG="$ESITO.log"
if [ -e "$ESITO" ] || [ -L "$ESITO" ]; then
  e_un_esito "$ESITO" ||
    fermo $E_PERCORSO "$ESITO esiste e non è un file di esito (servono solo 'commit: <40 caratteri>' ed 'exit: <numero>'): non lo tocco"
  non_tracciato "$ESITO" || fermo $E_PERCORSO "$ESITO è tracciato da git, o sta dentro .git: non lo tocco"
  rm -f "$ESITO" || fermo $E_PERCORSO "non riesco a togliere l'esito vecchio: $ESITO"
fi

# ---------------------------------------------------------------- controlli prima della partenza

[ -d "$WT_ARG" ] || fermo $E_WORKTREE "worktree inesistente: $WT_ARG"
WT="$(cd "$WT_ARG" && pwd -P)" || fermo $E_WORKTREE "worktree non accessibile: $WT_ARG"
TOP="$(git -C "$WT" rev-parse --show-toplevel 2>/dev/null)" || fermo $E_WORKTREE "$WT non è un worktree git"
[ "$TOP" -ef "$WT" ] || fermo $E_WORKTREE "$WT non è la radice del worktree (la radice è $TOP)"
SHA="$(git -C "$WT" rev-parse --verify 'HEAD^{commit}' 2>/dev/null)" || fermo $E_WORKTREE "$WT non ha un commit"
[ ${#SHA} -eq 40 ] || fermo $E_WORKTREE "commit non di 40 caratteri: $SHA"
MAIN_WT="$(git -C "$WT" worktree list --porcelain | sed -n '1s/^worktree //p')"
[ -n "$MAIN_WT" ] || fermo $E_WORKTREE "git worktree list fallito in $WT"
if [ -d "$MAIN_WT" ]; then
  MAIN_WT="$(cd "$MAIN_WT" && pwd -P)" || fermo $E_WORKTREE "checkout principale non accessibile"
fi

if [ -e "$LOG" ] || [ -L "$LOG" ]; then
  prima_riga=""
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && prima_riga="$(LC_ALL=C head -n 1 "$LOG")"
  case "$prima_riga" in
    "$MARCA_LOG"*) ;;
    *) fermo $E_PERCORSO "$LOG esiste e non è un log di suite.sh: non lo sovrascrivo" ;;
  esac
fi
# Dentro il worktree esito e log devono essere ignorati, altrimenti lo sporcano.
case "$ESITO" in
  "$WT"/*)
    for f in "$ESITO" "$LOG"; do
      git -C "$WT" check-ignore -q -- "$f" 2>/dev/null ||
        fermo $E_PERCORSO "$f è dentro il worktree e non è ignorato da git: scegli un percorso fuori"
    done
    ;;
esac
[ -w "${ESITO%/*}/" ] || fermo $E_PERCORSO "la cartella del file di esito non è scrivibile: ${ESITO%/*}"

# Modifiche non salvate, con il criterio di chiudi-task.sh: i link non tracciati che
# puntano dentro il checkout principale (node_modules, .husky/_) non sono lavoro.
# Stampa le voci sporche. Uscita: 0 pulito, 1 sporco, 2 git fallito.
controlla_worktree() {
  local voce percorso assoluto dest sporche="" elenco
  elenco="$(mktemp "${TMPDIR:-/tmp}/suite-status.XXXXXX")" || return 2
  if ! git -C "$WT" status --porcelain -z --untracked-files=all >"$elenco"; then
    rm -f "$elenco"
    return 2
  fi
  while IFS= read -r -d '' voce; do
    percorso="${voce:3}"
    percorso="${percorso%/}"
    assoluto="$WT/$percorso"
    if [ "${voce:0:2}" = "??" ] && [ -L "$assoluto" ]; then
      dest="$(cd "$assoluto" 2>/dev/null && pwd -P)" || dest=""
      case "$dest/" in
        "$WT"/*) ;;
        "$MAIN_WT"/*) continue ;;
      esac
    fi
    sporche="$sporche  $voce$NL"
  done <"$elenco"
  rm -f "$elenco"
  [ -z "$sporche" ] && return 0
  printf '%s' "$sporche"
  return 1
}

SPORCHE="$(controlla_worktree)"
case $? in
  0) ;;
  1) fermo $E_WORKTREE "modifiche non salvate in $WT:$NL$SPORCHE" ;;
  *) fermo $E_WORKTREE "git status fallito in $WT" ;;
esac

# ---------------------------------------------------------------- condizioni alla partenza

# Processi di vitest (compresi npm e worker) già in corso: non la shell che ha lanciato lo script.
conta_vitest() {
  local elenco
  elenco="$(ps -axww -o pid=,command= 2>/dev/null)" || { echo sconosciuto; return; }
  printf '%s\n' "$elenco" | LC_ALL=C awk '
    { eseguibile = $2; sub(/.*\//, "", eseguibile) }
    eseguibile ~ /^(node|npm|npx|pnpm|yarn|bun|vitest)/ && tolower($0) ~ /vitest/ { n++ }
    END { print n + 0 }'
}

carico() {
  local v
  v="$(LC_ALL=C sysctl -n vm.loadavg 2>/dev/null | awk '{ print $2 }' | tr ',' '.')"
  printf '%s' "${v:-sconosciuto}"
}

alimentazione() {
  case "$(LC_ALL=C pmset -g batt 2>/dev/null)" in
    *"'AC Power'"*) printf 'AC' ;;
    *"'Battery Power'"*) printf 'batteria' ;;
    *) printf 'sconosciuta' ;;
  esac
}

coperchio() {
  case "$(ioreg -r -k AppleClamshellState -d 1 2>/dev/null)" in
    *'"AppleClamshellState" = Yes'*) printf 'chiuso' ;;
    *'"AppleClamshellState" = No'*) printf 'aperto' ;;
    *) printf 'sconosciuto' ;;
  esac
}

VITEST="$(conta_vitest)"
CARICO="$(carico)"
ALIMENTAZIONE="$(alimentazione)"
COPERCHIO="$(coperchio)"

# ---------------------------------------------------------------- suite

printf '%s: commit %s, cartella %s\n' "$MARCA_LOG" "$SHA" "$WT" >"$LOG" ||
  fermo $E_SCRITTURA "non riesco a scrivere il log: $LOG"

# -w lega caffeinate alla vita dello script anche se questo viene ucciso con KILL.
if command -v caffeinate >/dev/null 2>&1; then
  caffeinate -ims -w $$ </dev/null >/dev/null 2>&1 &
  PID_CAFFE=$!
else
  err "ATTENZIONE: caffeinate non c'è, il Mac può sospendersi durante la suite."
fi

stampa "== Suite avviata sul commit $SHA"
stampa "== Log: $LOG"

read -r INIZIO_S INIZIO <<EOF
$(date '+%s %Y-%m-%dT%H:%M:%S%z')
EOF

# set -m solo per il lancio: la suite ha un gruppo di processi suo, che si può fermare
# per intero senza toccare altro.
LANCIO=1
set -m
if [ $# -eq 1 ]; then
  (cd "$WT" && exec bash -o pipefail -c "$1") </dev/null >>"$LOG" 2>&1 &
else
  (cd "$WT" && exec "$@") </dev/null >>"$LOG" 2>&1 &
fi
PID_SUITE=$!
set +m
wait "$PID_SUITE" 2>/dev/null
CODICE=$?
GRUPPO_SUITE="$PID_SUITE"
PID_SUITE=""
LANCIO=0

read -r FINE_S FINE <<EOF
$(date '+%s %Y-%m-%dT%H:%M:%S%z')
EOF
DURATA=$((FINE_S - INIZIO_S))

# ---------------------------------------------------------------- validità

NON_VALIDA=""
SHA_DOPO="$(git -C "$WT" rev-parse --verify 'HEAD^{commit}' 2>/dev/null)" || SHA_DOPO="illeggibile"
[ "$SHA_DOPO" = "$SHA" ] || NON_VALIDA="HEAD è cambiato durante la suite ($SHA_DOPO)"
SPORCHE="$(controlla_worktree)"
case $? in
  0) SPORCHE="" ;;
  1) NON_VALIDA="${NON_VALIDA:+$NON_VALIDA; }il worktree si è sporcato durante la suite" ;;
  *) NON_VALIDA="${NON_VALIDA:+$NON_VALIDA; }git status fallito dopo la suite" ;;
esac
ESITO_EXIT=$CODICE
if [ -n "$NON_VALIDA" ] && [ "$CODICE" -eq 0 ]; then
  ESITO_EXIT=$E_NON_VALIDA
fi

# ---------------------------------------------------------------- sospensioni

# Legge "pmset -g log" e stampa "<numero> <secondi>" delle sospensioni nella finestra.
# Contano solo gli eventi di tipo esattamente Sleep, Wake o DarkWake: "Wake Requests",
# "Kernel Client Acks" e simili non sono risvegli.
# Esce con errore se il registro non si legge o comincia dopo la partenza.
misura_sospensioni() {
  LC_ALL=C pmset -g log >"$TMP_PMSET" 2>/dev/null || return 1
  LC_ALL=C awk -v ini="$INIZIO_S" -v fine="$FINE_S" '
    function giorni(a, m, g,   era, anno_era, giorno_anno) {
      if (m <= 2) a--
      era = int(a / 400)
      anno_era = a - era * 400
      giorno_anno = int((153 * (m > 2 ? m - 3 : m + 9) + 2) / 5) + g - 1
      return era * 146097 + anno_era * 365 + int(anno_era / 4) - int(anno_era / 100) + giorno_anno - 719468
    }
    # "AAAA-MM-GG hh:mm:ss +hhmm"
    function epoca(r,   fuso) {
      fuso = substr(r, 22, 2) * 3600 + substr(r, 24, 2) * 60
      if (substr(r, 21, 1) == "-") fuso = -fuso
      return giorni(substr(r, 1, 4) + 0, substr(r, 6, 2) + 0, substr(r, 9, 2) + 0) * 86400 \
        + substr(r, 12, 2) * 3600 + substr(r, 15, 2) * 60 + substr(r, 18, 2) - fuso
    }
    # La sospensione viene tagliata alla finestra della suite.
    function chiudi(t,   da, a) {
      da = dal < ini ? ini : dal
      a = t > fine ? fine : t
      if (a > da) { n++; totale += a - da }
      dorme = 0
    }
    /^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9] [+-][0-9][0-9][0-9][0-9] / {
      t = epoca($0)
      if (!lette || t < prima) prima = t
      lette++
      tipo = substr($0, 27)
      sub(/(\t|  ).*/, "", tipo)
      sub(/ +$/, "", tipo)
      if (tipo == "Sleep") { if (!dorme) { dorme = 1; dal = t } }
      else if (dorme && (tipo == "Wake" || tipo == "DarkWake")) chiudi(t)
    }
    END {
      if (!lette || prima > ini) exit 1
      if (dorme) chiudi(fine)
      printf "%d %d\n", n, totale
    }' "$TMP_PMSET"
}

# Il temporaneo si crea qui, nella shell principale, così pulisci lo toglie anche
# dopo un'interruzione.
SOSP_N="sconosciuto"
SOSP_S="sconosciuto"
if TMP_PMSET="$(mktemp "${TMPDIR:-/tmp}/suite-pmset.XXXXXX")" && RISULTATO="$(misura_sospensioni)"; then
  SOSP_N="${RISULTATO% *}"
  SOSP_S="${RISULTATO#* }"
fi

# ---------------------------------------------------------------- misura

MISURE="${SUITE_MISURE:-$HOME/projects/system-analysis/consumi/suite.tsv}"
scrivi_misura() {
  local cartella="${WT//$TAB/ }"
  cartella="${cartella//$NL/ }"
  mkdir -p "$(dirname -- "$MISURE")" || return 1
  if [ ! -s "$MISURE" ]; then
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
      inizio fine durata_s cartella commit exit vitest_in_corso carico_1m \
      sospensioni sospensione_s alimentazione coperchio >>"$MISURE" || return 1
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$INIZIO" "$FINE" "$DURATA" "$cartella" "$SHA" "$CODICE" "$VITEST" "$CARICO" \
    "$SOSP_N" "$SOSP_S" "$ALIMENTAZIONE" "$COPERCHIO" >>"$MISURE"
}
scrivi_misura 2>/dev/null || err "ATTENZIONE: misura non scritta in $MISURE (l'esito non cambia)."

# ---------------------------------------------------------------- riassunto

if [ "$CODICE" -eq 0 ]; then
  STATO="VERDE"
  CODA=15
else
  STATO="ROSSA"
  CODA=80
fi
stampa "-- ultime $CODA righe del log --"
tail -n +2 "$LOG" | tail -n "$CODA" | LC_ALL=C sed $'s/\x1b\\[[0-9;?]*[A-Za-z]//g' | LC_ALL=C cut -b 1-600
stampa "-- fine del log --"
stampa "== Suite $STATO (exit $CODICE), durata $((DURATA / 60)) min $((DURATA % 60)) s"
stampa "== Sospensioni: $SOSP_N, secondi: $SOSP_S"
stampa "== Log completo: $LOG"

if [ "$SOSP_S" = "sconosciuto" ]; then
  err "ATTENZIONE: registro di pmset non leggibile, non so se il Mac si è sospeso."
elif [ "$SOSP_S" -gt $SOGLIA_SOSPENSIONE ]; then
  err "ATTENZIONE: il Mac è stato sospeso per $SOSP_S secondi durante la suite."
  if [ "$CODICE" -ne 0 ]; then
    err "  I test rossi per tempo scaduto non contano: rilancia la suite."
  fi
  err "  Tieni il coperchio aperto e l'alimentatore collegato."
fi
if [ "$DURATA" -gt $SOGLIA_DURATA ]; then
  err "ATTENZIONE: la suite è durata più di $((SOGLIA_DURATA / 60)) minuti."
fi
if kill -0 -- "-$GRUPPO_SUITE" 2>/dev/null; then
  err "ATTENZIONE: la suite ha lasciato processi in esecuzione (gruppo $GRUPPO_SUITE): non li ho fermati."
fi

# ---------------------------------------------------------------- esito

# Scrittura atomica: file temporaneo nella stessa cartella, poi rinomina.
scrivi_esito() {
  # La suite può aver messo altro a quel percorso: non lo si sovrascrive.
  if [ -e "$ESITO" ] || [ -L "$ESITO" ]; then
    e_un_esito "$ESITO" && non_tracciato "$ESITO" || return 1
  fi
  TMP_ESITO="$(mktemp "$ESITO.tmp.XXXXXX")" || return 1
  {
    printf 'commit: %s\nexit: %s\n' "$SHA" "$ESITO_EXIT"
    if [ -n "$NON_VALIDA" ]; then
      printf 'suite-exit: %s\nnota: %s\n' "$CODICE" "$NON_VALIDA"
    fi
  } >"$TMP_ESITO" || return 1
  mv -f "$TMP_ESITO" "$ESITO" || return 1
  TMP_ESITO=""
}
if ! scrivi_esito; then
  err "ERRORE: non riesco a scrivere il file di esito: $ESITO (exit della suite: $CODICE)"
  exit $E_SCRITTURA
fi

if [ -n "$NON_VALIDA" ]; then
  err "ESITO NON VALIDO: $NON_VALIDA."
  [ -z "$SPORCHE" ] || err "$SPORCHE"
  err "  Nel file di esito: exit: $ESITO_EXIT. Sistema il worktree e rilancia la suite."
fi
stampa "== Esito: $ESITO (commit $SHA, exit $ESITO_EXIT)"
exit "$ESITO_EXIT"
