#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] COMMAND OPERAND

Chat with the user through a Markdown file,
whose last level-2 heading says whose turn it is:
"## agent" or "## user".
Fenced code blocks are skipped when looking for it.

Commands:
  on PROJECT_ROOT         Turn chatting through a file on for the project's
                          sessions: create PROJECT_ROOT/.meta/chat-file/enabled.
                          Removing that file turns it off; chat files stay.
  new PROJECT_ROOT        Create PROJECT_ROOT/.meta/chat-file/ if missing
                          and a new empty chat file in it, named by the UTC
                          time, such as 2026-12-17T103000Z.md; print its path.
  say FILE                Append standard input to FILE as the agent's turn,
                          then "## user". Refused unless it is the agent's turn
                          or FILE has no turn yet, and where the text has
                          a level-2 heading outside a fenced code block.
  read FILE               Print the user's message: the last "## user" section,
                          without blank lines around it.
                          Refused unless it is the agent's turn.
  turn FILE               Print whose turn it is: agent, user,
                          none (no level-2 heading yet) or other
                          (the last level-2 heading names neither).
  wait FILE               Wait until it is the agent's turn.
                          Fails if FILE goes away.

PROJECT_ROOT is an absolute path.

  -h, --help              Show this help

Environment:
  CHAT_FILE_INTERVAL      Seconds between checks in wait (default: 2)
HELP
}

warn() {
  printf '%s: %s\n' "${script_name}" "$*" >&2
}

parse_arguments() {
  declare argument
  while (($#)); do
    argument="$1"
    shift
    case "${argument}" in
    -h | --help) kwargs[help]=1 ;;
    --)
      args+=("$@")
      break
      ;;
    -?*)
      warn "unknown option '${argument}'"
      return 1
      ;;
    *) args+=("${argument}") ;;
    esac
  done
  if [[ -n "${kwargs[help]+defined}" ]]; then
    return
  fi
  if ((${#args[@]} != 2)); then
    warn "expected COMMAND and OPERAND"
    return 1
  fi
  case "${args[0]}" in
  on | new) validate_root "${args[1]}" || return ;;
  say | read | turn | wait) ;;
  *)
    warn "unknown command '${args[0]}'"
    return 1
    ;;
  esac
  validate_interval "${CHAT_FILE_INTERVAL:-2}" || return
}

# Refuse a root that is relative or not a directory,
# since the current directory of an agent's shell drifts.
validate_root() {
  declare root="$1"
  if [[ "${root}" != /* ]]; then
    warn "not an absolute path: '${root}'"
    return 1
  fi
  if ! [[ -d "${root}" ]]; then
    warn "not a directory: '${root}'"
    return 1
  fi
}

validate_interval() {
  declare interval="$1"
  if ! [[ "${interval}" =~ ^[1-9][0-9]*$ ]]; then
    warn "CHAT_FILE_INTERVAL is not a positive number of seconds:" \
      "'${interval}'"
    return 1
  fi
}

# Print the level-2 headings of standard input
# that are outside fenced code blocks.
level_2_headings() {
  awk '
    /^(```|~~~)/ { fenced = !fenced; next }
    !fenced && /^## / { print }
  '
}

# Print whose turn it is in file: agent, user, none or other.
whose_turn() {
  declare file="$1"
  declare last
  last="$(level_2_headings <"${file}" | tail -n 1)" || return
  if [[ -z "${last}" ]]; then
    printf 'none\n'
  elif [[ "${last}" =~ ^'## agent'[[:space:]]*$ ]]; then
    printf 'agent\n'
  elif [[ "${last}" =~ ^'## user'[[:space:]]*$ ]]; then
    printf 'user\n'
  else
    printf 'other\n'
  fi
}

require_file() {
  declare file="$1"
  if ! [[ -f "${file}" ]]; then
    warn "no chat file '${file}'"
    return 1
  fi
}

# Create the chat directory of the project root in args
# and the file in it that turns chatting on for the project's sessions.
enable_chat() {
  declare directory="${args[1]%/}/.meta/chat-file"
  mkdir -p -- "${directory}" || return
  : >>"${directory}/enabled" || return
}

# Create the chat directory of the project root in args
# and a new chat file in it; print the file's path.
# The file is created only where none has the name,
# so that two sessions starting in the same second never share one.
new_chat() {
  declare directory="${args[1]%/}/.meta/chat-file"
  declare file
  mkdir -p -- "${directory}" || return
  for _ in 1 2 3; do
    file="${directory}/$(date -u +%Y-%m-%dT%H%M%SZ).md" || return
    if (set -C && : >"${file}") 2>/dev/null; then
      printf '%s\n' "${file}"
      return
    fi
    sleep 1 || return
  done
  warn "could not create a new chat file in '${directory}'"
  return 1
}

# Append standard input to the chat file in args as the agent's turn,
# then hand the turn to the user.
# The file is appended to, never replaced,
# so that nothing the user wrote is lost and an open editor keeps the file.
say() {
  declare file="${args[1]}"
  declare turn message last_byte text=''
  require_file "${file}" || return
  turn="$(whose_turn "${file}")" || return
  case "${turn}" in
  agent | none) ;;
  *)
    warn "not the agent's turn in '${file}': ${turn}"
    return 1
    ;;
  esac
  message="$(cat)" || return
  if [[ -z "${message//[[:space:]]/}" ]]; then
    warn "no message on standard input"
    return 1
  fi
  if [[ -n "$(level_2_headings <<<"${message}")" ]]; then
    warn "the message has a level-2 heading; use ### or lower"
    return 1
  fi
  last_byte="$(tail -c 1 -- "${file}")" || return
  if [[ -n "${last_byte}" ]]; then
    text+=$'\n'
  fi
  if [[ "${turn}" == none ]]; then
    if [[ -s "${file}" ]]; then
      text+=$'\n'
    fi
    text+=$'## agent\n'
  fi
  text+=$'\n'"${message}"$'\n\n## user\n'
  printf '%s' "${text}" >>"${file}" || return
}

# Print the user's message in the chat file in args:
# the lines between the last "## user" heading and the last "## agent",
# outside fenced code blocks, without blank lines at either end.
read_message() {
  declare file="${args[1]}"
  declare turn
  require_file "${file}" || return
  turn="$(whose_turn "${file}")" || return
  if [[ "${turn}" != agent ]]; then
    warn "no message from the user in '${file}': the turn is ${turn}"
    return 1
  fi
  awk '
    { line[NR] = $0 }
    /^(```|~~~)/ { fenced = !fenced; next }
    !fenced && /^## user[[:space:]]*$/ { user = NR }
    !fenced && /^## agent[[:space:]]*$/ { agent = NR }
    END {
      if (user == 0 || user > agent) exit
      first = user + 1
      last = agent - 1
      while (first <= last && line[first] ~ /^[[:space:]]*$/) first++
      while (last >= first && line[last] ~ /^[[:space:]]*$/) last--
      for (i = first; i <= last; i++) print line[i]
    }
  ' "${file}"
}

# Wait until it is the agent's turn in the chat file in args.
wait_for_turn() {
  declare file="${args[1]}"
  declare turn
  while :; do
    require_file "${file}" || return
    turn="$(whose_turn "${file}")" || return
    if [[ "${turn}" == agent ]]; then
      return
    fi
    sleep "${CHAT_FILE_INTERVAL:-2}" || return
  done
}

# Run the command in args: COMMAND and its OPERAND.
# Reads CHAT_FILE_INTERVAL for wait.
run() {
  case "${args[0]}" in
  on) enable_chat || return ;;
  new) new_chat || return ;;
  say) say || return ;;
  read) read_message || return ;;
  turn)
    require_file "${args[1]}" || return
    whose_turn "${args[1]}" || return
    ;;
  wait) wait_for_turn || return ;;
  esac
}

main() {
  declare script_name
  script_name="$(basename -- "${BASH_SOURCE[0]}")" || return

  declare -A kwargs=()
  declare -a args=()

  parse_arguments "$@" || return
  if [[ -n "${kwargs[help]+defined}" ]]; then
    __help
    return
  fi

  run || return
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  set -euo pipefail
  main "$@"
fi
