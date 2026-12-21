#!/bin/bash
# Chiude un task di una feature M o L: lo unisce nel ramo della feature, lancia i
# comandi di chiusura di project.md e solo dopo toglie worktree e ramo del task.
# Non rilancia la suite, non fa push, non usa --force, -D o --no-verify.
# Compatibile con il bash 3.2 di macOS. Uso e formati: README.md accanto a questo file.
#
# Niente "set -e": ogni passo controlla il proprio esito in modo esplicito.
set -u
set -o pipefail

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR

NL=$'\n'

# Codici di uscita
E_STOP=1      # condizione non soddisfatta, niente è stato toccato
E_USO=2       # argomenti sbagliati
E_UNIONE=3    # unione non riuscita
E_CONTROLLI=4 # unione fatta, comandi di chiusura rossi, niente cancellato
E_PULIZIA=5   # unione e controlli a posto, pulizia non completata

uso() {
  cat <<'FINE'
Uso: chiudi-task.sh [opzioni] <checkout-feature> <ramo-task> <ramo-feature> <file-esito>

  <checkout-feature>  cartella in cui è attivo il ramo della feature
  <ramo-task>         task/<feature>/<id>
  <ramo-feature>      ramo in cui unire il task
  <file-esito>        esito salvato della suite completa (righe "commit:" ed "exit:")

Opzioni:
  --project <file>        project.md del progetto (in alternativa la variabile PROJECT_MD)
  --worktree <cartella>   worktree del task (se manca, lo trova da "git worktree list")

Opzioni per la riga di metrics.md:
  --task <nome>  --peso-iniziale <p>  --peso-finale <p>  --rischi <r>
  --inizio <data-ora>  --fine <data-ora>  --tentativi <n>  --controlli-min <n>
FINE
}

err() { printf '%s\n' "$*" >&2; }

stop() {
  err "STOP: $*"
  err "Niente è stato unito né cancellato."
  exit $E_STOP
}

errore_uso() {
  err "ERRORE: $*"
  uso >&2
  exit $E_USO
}

# ---------------------------------------------------------------- argomenti

PROJECT_MD="${PROJECT_MD:-}"
WT=""
M_TASK=""
M_PESO_I="<PESO_INIZIALE?>"
M_PESO_F="<PESO_FINALE?>"
M_RISCHI="<RISCHI?>"
M_INIZIO="<INIZIO?>"
M_FINE=""
M_TENTATIVI="<TENTATIVI?>"
M_CONTROLLI="<CONTROLLI_MIN?>"
CO="" TASK="" FEATURE="" ESITO=""
NPOS=0

while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) uso; exit 0 ;;
    --project|--worktree|--task|--peso-iniziale|--peso-finale|--rischi|--inizio|--fine|--tentativi|--controlli-min)
      [ $# -ge 2 ] && [ -n "$2" ] || errore_uso "manca il valore di $1"
      case "$2" in
        *'|'*|*"$NL"*) errore_uso "il valore di $1 non può contenere | o andare a capo" ;;
      esac
      case "$1" in
        --project) PROJECT_MD="$2" ;;
        --worktree) WT="$2" ;;
        --task) M_TASK="$2" ;;
        --peso-iniziale) M_PESO_I="$2" ;;
        --peso-finale) M_PESO_F="$2" ;;
        --rischi) M_RISCHI="$2" ;;
        --inizio) M_INIZIO="$2" ;;
        --fine) M_FINE="$2" ;;
        --tentativi) M_TENTATIVI="$2" ;;
        --controlli-min) M_CONTROLLI="$2" ;;
      esac
      shift 2
      ;;
    -*) errore_uso "opzione sconosciuta: $1" ;;
    *)
      NPOS=$((NPOS + 1))
      case $NPOS in
        1) CO="$1" ;;
        2) TASK="$1" ;;
        3) FEATURE="$1" ;;
        4) ESITO="$1" ;;
        *) errore_uso "argomento in più: $1" ;;
      esac
      shift
      ;;
  esac
done

[ $NPOS -eq 4 ] || errore_uso "servono 4 argomenti, ricevuti $NPOS"
[ -n "$PROJECT_MD" ] || errore_uso "manca il percorso di project.md (--project o PROJECT_MD)"

# ---------------------------------------------------------------- controlli prima dell'unione

case "$TASK" in
  task/?*/?*) ;;
  *) stop "il ramo del task deve essere task/<feature>/<id>, ricevuto: $TASK" ;;
esac
case "$FEATURE" in
  main|master|develop) stop "$FEATURE non è un ramo di feature" ;;
  "$TASK") stop "ramo del task e ramo della feature coincidono" ;;
esac

[ -d "$CO" ] || stop "cartella del checkout inesistente: $CO"
CO="$(cd "$CO" && pwd -P)" || stop "cartella del checkout non accessibile"
TOP="$(git -C "$CO" rev-parse --show-toplevel 2>/dev/null)" || stop "$CO non è un checkout git"
[ "$TOP" -ef "$CO" ] || stop "$CO non è la radice del checkout (la radice è $TOP)"

git -C "$CO" show-ref --verify --quiet "refs/heads/$TASK" || stop "il ramo $TASK non esiste"
git -C "$CO" show-ref --verify --quiet "refs/heads/$FEATURE" || stop "il ramo $FEATURE non esiste"
TASK_SHA="$(git -C "$CO" rev-parse --verify "refs/heads/$TASK^{commit}")" || stop "punta di $TASK illeggibile"

# Cartella del worktree in cui è attivo un ramo (vuoto se non è attivo da nessuna parte).
worktree_di() {
  git -C "$CO" worktree list --porcelain | awk -v ref="refs/heads/$1" '
    /^worktree / { dir = substr($0, 10) }
    /^branch /   { if (substr($0, 8) == ref) print dir }'
}
MAIN_WT="$(git -C "$CO" worktree list --porcelain | sed -n '1s/^worktree //p')"

# Il ramo della feature deve essere attivo nella cartella data e solo lì.
FEATURE_DIRS="$(worktree_di "$FEATURE")"
if [ -n "$FEATURE_DIRS" ]; then
  while IFS= read -r d; do
    [ "$d" -ef "$CO" ] || stop "il ramo $FEATURE è occupato da un altro worktree: $d"
  done <<EOF
$FEATURE_DIRS
EOF
fi
HEAD_REF="$(git -C "$CO" symbolic-ref -q HEAD || true)"
[ "$HEAD_REF" = "refs/heads/$FEATURE" ] ||
  stop "in $CO non è attivo $FEATURE (HEAD: ${HEAD_REF:-staccata})"

if git -C "$CO" rev-parse -q --verify MERGE_HEAD >/dev/null; then
  stop "in $CO c'è un'unione a metà: chiudila prima di rilanciare"
fi
SPORCO="$(git -C "$CO" status --porcelain --untracked-files=no)" || stop "git status fallito in $CO"
[ -z "$SPORCO" ] || stop "in $CO ci sono modifiche non salvate:
$SPORCO"

# Worktree del task.
TASK_DIRS="$(worktree_di "$TASK")"
if [ -n "$WT" ]; then
  [ -d "$WT" ] || stop "worktree del task inesistente: $WT"
  WT="$(cd "$WT" && pwd -P)" || stop "worktree del task non accessibile"
  [ -n "$TASK_DIRS" ] && [ "$TASK_DIRS" -ef "$WT" ] ||
    stop "$WT non è il worktree di $TASK (attivo in: ${TASK_DIRS:-nessun worktree})"
elif [ -n "$TASK_DIRS" ]; then
  WT="$TASK_DIRS"
  [ -d "$WT" ] || stop "il worktree registrato per $TASK non esiste più: $WT (vedi git worktree prune)"
fi
if [ -n "$WT" ]; then
  if [ "$WT" -ef "$CO" ] || [ "$WT" -ef "$MAIN_WT" ]; then
    stop "$TASK è attivo nel checkout principale o in quello della feature: non è un worktree da togliere"
  fi
fi

# Modifiche non salvate nel worktree del task. I link non tracciati che puntano
# dentro il checkout (node_modules, .husky/_) non sono lavoro: si elencano in LINKS.
LINKS=""
controlla_worktree() {
  local voce percorso assoluto dest sporche="" elenco
  LINKS=""
  elenco="$(mktemp "${TMPDIR:-/tmp}/chiudi-task-status.XXXXXX")" || return 2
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
        "$CO"/*|"$MAIN_WT"/*)
          LINKS="$LINKS$percorso$NL"
          continue
          ;;
      esac
    fi
    sporche="$sporche  $voce$NL"
  done <"$elenco"
  rm -f "$elenco"
  [ -z "$sporche" ] && return 0
  printf '%s' "$sporche"
  return 1
}
if [ -n "$WT" ]; then
  # LINKS va calcolato nella shell corrente, quindi niente sottoshell: l'elenco va su stderr.
  controlla_worktree >&2
  case $? in
    0) ;;
    1) stop "il worktree del task ha le modifiche non salvate elencate sopra: $WT" ;;
    *) stop "git status fallito in $WT" ;;
  esac
fi

# Esito salvato della suite.
[ -f "$ESITO" ] || stop "esito della suite mancante: $ESITO"
campo_esito() { sed -n "s/^$1:[[:space:]]*//p" "$ESITO" | tr -d '\r' | sed 's/[[:space:]]*$//'; }
N_EXIT="$(grep -c '^exit:' "$ESITO")"
N_COMMIT="$(grep -c '^commit:' "$ESITO")"
[ "$N_EXIT" = 1 ] && [ "$N_COMMIT" = 1 ] ||
  stop "l'esito deve avere una sola riga 'exit:' e una sola 'commit:' ($ESITO)"
SUITE_EXIT="$(campo_esito exit)"
SUITE_SHA="$(campo_esito commit)"
[ "$SUITE_EXIT" = 0 ] || stop "la suite completa non è verde (exit: ${SUITE_EXIT:-vuoto})"
# La suite deve essere girata sulla punta del task, o su un suo antenato se i commit
# successivi toccano solo file di test.
file_di_test() {
  case "/$1" in
    */__tests__/*|*/tests/*|*/test/*|*/e2e/*) return 0 ;;
  esac
  case "${1##*/}" in
    *.test.*|*.spec.*) return 0 ;;
  esac
  return 1
}

# Controlla un commit alla volta: un file non di test modificato e poi ripristinato
# conta lo stesso. --no-renames mostra anche il vecchio percorso di uno spostamento,
# -m confronta un commit di unione con ciascun genitore.
commit_solo_test() {
  local elenco commits c f altri="" test_dopo=""
  elenco="$(mktemp "${TMPDIR:-/tmp}/chiudi-task-diff.XXXXXX")" || stop "non riesco a creare un file temporaneo"
  commits="$(git -C "$CO" rev-list "$SUITE_SHA..$TASK_SHA")" || stop "git rev-list fallito"
  for c in $commits; do
    git -C "$CO" diff-tree -r -m -z --no-renames --no-commit-id --name-only "$c" >"$elenco" ||
      { rm -f "$elenco"; stop "git diff-tree fallito sul commit $c"; }
    while IFS= read -r -d '' f; do
      if file_di_test "$f"; then
        test_dopo="$test_dopo  $f$NL"
      else
        altri="$altri  $f$NL"
      fi
    done <"$elenco"
  done
  rm -f "$elenco"
  [ -z "$altri" ] || stop "la suite è girata su $SUITE_SHA e dopo ci sono commit che toccano file non di test:
${altri%"$NL"}"
  echo "== La suite è girata su $SUITE_SHA; i commit successivi toccano solo file di test:"
  printf '%s' "$test_dopo" | LC_ALL=C sort -u
}

if [ "$SUITE_SHA" != "$TASK_SHA" ]; then
  case "$SUITE_SHA" in
    *[!0-9a-f]*) SUITE_VALIDO=0 ;;
    *) [ ${#SUITE_SHA} -eq 40 ] && SUITE_VALIDO=1 || SUITE_VALIDO=0 ;;
  esac
  if [ "$SUITE_VALIDO" != 1 ] ||
    ! git -C "$CO" merge-base --is-ancestor "$SUITE_SHA" "$TASK_SHA" 2>/dev/null; then
    stop "la suite è girata su ${SUITE_SHA:-vuoto}, che non è la punta di $TASK ($TASK_SHA) né un suo antenato"
  fi
  commit_solo_test
fi

# Comandi di chiusura: primo blocco recintato della sezione "## Comandi di chiusura".
[ -f "$PROJECT_MD" ] || stop "project.md inesistente: $PROJECT_MD"
BLOCCO="$(tr -d '\r' <"$PROJECT_MD" | awk '
  stato == 0 && /^## Comandi di chiusura[[:space:]]*$/ { stato = 1; next }
  stato == 1 && /^## /  { exit }
  stato == 1 && /^(~~~|```)/ { stato = 2; next }
  stato == 2 && /^(~~~|```)/ { print "__FINE__"; exit }
  stato == 2 { print }')"
[ "${BLOCCO##*"$NL"}" = "__FINE__" ] ||
  stop "in $PROJECT_MD manca la sezione '## Comandi di chiusura' con un blocco recintato completo"

# Lette più sotto per nome (${!v}).
# shellcheck disable=SC2034
CMD_typecheck="" CMD_lint="" CMD_guards=""
while IFS= read -r riga; do
  case "$riga" in
    __FINE__|'#'*) continue ;;
  esac
  [ -n "${riga//[[:space:]]/}" ] || continue
  case "$riga" in
    typecheck:*) chiave=typecheck ;;
    lint:*) chiave=lint ;;
    guards:*) chiave=guards ;;
    *) stop "riga non riconosciuta nel blocco dei comandi di chiusura: $riga" ;;
  esac
  valore="${riga#*:}"
  valore="${valore#"${valore%%[![:space:]]*}"}"
  valore="${valore%"${valore##*[![:space:]]}"}"
  [ -n "$valore" ] || stop "comando vuoto per '$chiave' (scrivi 'nessuno' se non esiste)"
  gia="CMD_$chiave"
  [ -z "${!gia}" ] || stop "'$chiave' compare due volte nel blocco dei comandi di chiusura"
  printf -v "CMD_$chiave" '%s' "$valore"
done <<EOF
$BLOCCO
EOF
for chiave in typecheck lint guards; do
  v="CMD_$chiave"
  [ -n "${!v}" ] || stop "manca '$chiave:' nel blocco dei comandi di chiusura di $PROJECT_MD"
done

# ---------------------------------------------------------------- unione

PRIMA="$(git -C "$CO" rev-parse HEAD)" || stop "HEAD illeggibile in $CO"
if git -C "$CO" merge-base --is-ancestor "$TASK_SHA" HEAD; then
  echo "== $TASK è già in $FEATURE: salto l'unione e lancio i controlli"
else
  echo "== Unisco $TASK ($TASK_SHA) in $FEATURE"
  if ! git -C "$CO" merge --no-edit "$TASK" </dev/null; then
    err "STOP: unione non riuscita. Non ho cancellato nulla."
    CONFLITTI="$(git -C "$CO" diff --name-only --diff-filter=U)"
    if [ -n "$CONFLITTI" ]; then
      err "File in conflitto in $CO (unione lasciata aperta):"
      err "$CONFLITTI"
      err "Risolvi, chiudi l'unione con git commit e rilancia lo script."
    fi
    exit $E_UNIONE
  fi
fi

# ---------------------------------------------------------------- comandi di chiusura

LOGDIR="$(mktemp -d "${TMPDIR:-/tmp}/chiudi-task.XXXXXX")" || {
  err "STOP: non riesco a creare la cartella dei log. Unione fatta, niente cancellato."
  exit $E_CONTROLLI
}

# Stampa le righe di errore di un log: tutto se è breve, altrimenti le righe che
# nominano il fallimento più la coda.
mostra_errori() {
  local log="$1" pulito="$1.pulito" trovate="$1.errori" n
  LC_ALL=C sed $'s/\x1b\\[[0-9;?]*[A-Za-z]//g' "$log" >"$pulito"
  n="$(wc -l <"$pulito" | tr -d ' ')"
  if [ "$n" -le 150 ]; then
    cat "$pulito"
    return
  fi
  LC_ALL=C grep -a -E 'FAIL|✗|×|✖|✘|^not ok|error TS[0-9]+|[A-Za-z]*Error:|AssertionError|^[[:space:]]+[0-9]+:[0-9]+[[:space:]]+error|^/[^ ]+$|(^|[[:space:]])[Ee]rror([[:space:]]|:)' "$pulito" >"$trovate"
  echo "-- righe di errore --"
  head -n 300 "$trovate"
  if [ "$(wc -l <"$trovate" | tr -d ' ')" -gt 300 ]; then
    echo "[altre righe di errore omesse: vedi il log completo]"
  fi
  echo "-- ultime 40 righe --"
  tail -n 40 "$pulito"
}

ROSSI=""
for chiave in typecheck lint guards; do
  v="CMD_$chiave"
  comando="${!v}"
  if [ "$comando" = "nessuno" ]; then
    echo "== $chiave: saltato (dichiarato 'nessuno' in project.md)"
    continue
  fi
  echo "== $chiave: $comando"
  (cd "$CO" && bash -o pipefail -c "$comando") </dev/null >"$LOGDIR/$chiave.log" 2>&1
  codice=$?
  if [ $codice -eq 0 ]; then
    echo "   verde"
  else
    echo "   ROSSO (exit $codice)"
    ROSSI="$ROSSI $chiave"
    mostra_errori "$LOGDIR/$chiave.log"
    echo "-- log completo: $LOGDIR/$chiave.log"
  fi
done

if [ -n "$ROSSI" ]; then
  err "STOP: comandi di chiusura rossi:$ROSSI"
  err "L'unione resta in $FEATURE (prima dell'unione: $PRIMA). Ramo e worktree del task non sono stati toccati."
  exit $E_CONTROLLI
fi
rm -rf "$LOGDIR"

# ---------------------------------------------------------------- pulizia

pulizia_fallita() {
  err "STOP: $*"
  err "Unione fatta e controlli verdi; pulizia non completata."
  exit $E_PULIZIA
}

# Lo stato può essere cambiato mentre giravano i controlli: si rilegge tutto.
ORA_SHA="$(git -C "$CO" rev-parse --verify "refs/heads/$TASK^{commit}")" || pulizia_fallita "$TASK non si legge più"
[ "$ORA_SHA" = "$TASK_SHA" ] ||
  pulizia_fallita "$TASK è avanzato durante i controlli ($ORA_SHA): non cancello nulla"
git -C "$CO" merge-base --is-ancestor "$ORA_SHA" "refs/heads/$FEATURE" ||
  pulizia_fallita "la punta di $TASK non è antenata di $FEATURE: non cancello nulla"
[ "$(git -C "$CO" symbolic-ref -q HEAD || true)" = "refs/heads/$FEATURE" ] ||
  pulizia_fallita "in $CO non è più attivo $FEATURE: non cancello nulla"

TOLTI=""
rimetti_link() {
  local l dest
  while IFS='|' read -r l dest; do
    [ -n "$l" ] && [ ! -e "$WT/$l" ] && ln -s "$dest" "$WT/$l"
  done <<EOF
$TOLTI
EOF
}

if [ -n "$WT" ]; then
  controlla_worktree >&2 ||
    pulizia_fallita "il worktree del task ha ora modifiche non salvate: $WT"
  while IFS= read -r l; do
    [ -n "$l" ] || continue
    dest="$(readlink "$WT/$l")"
    rm "$WT/$l" || pulizia_fallita "non riesco a togliere il link $WT/$l"
    TOLTI="$TOLTI$l|$dest$NL"
  done <<EOF
$LINKS
EOF
  if ! git -C "$CO" worktree remove "$WT"; then
    rimetti_link
    pulizia_fallita "git worktree remove non riuscito: $WT (ramo $TASK conservato)"
  fi
  echo "== Worktree tolto: $WT"
fi

git -C "$CO" branch -d "$TASK" || pulizia_fallita "git branch -d $TASK non riuscito"

# ---------------------------------------------------------------- riga per metrics.md

NOME_FEATURE="${TASK#task/}"
NOME_FEATURE="${NOME_FEATURE%/*}"
[ -n "$M_TASK" ] || M_TASK="${TASK##*/}"
[ -n "$M_FINE" ] || M_FINE="$(date '+%Y-%m-%d %H:%M')"

echo "== Task chiuso. Nessun push. Riga per metrics.md:"
printf '| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |\n' \
  "$(date '+%Y-%m-%d')" "$NOME_FEATURE" "$M_TASK" "$M_PESO_I" "$M_PESO_F" "$M_RISCHI" \
  "$M_INIZIO" "$M_FINE" "$M_TENTATIVI" "$M_CONTROLLI"
