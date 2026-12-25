#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] [PROJECT]

Print the description of each instruction backlog entry in effect
in PROJECT, by default the current directory, as version 3.3.0 keeps them:
entries in .boni/instruction-backlog/
whose decisions.md starts with "status: active" or "status: drafted".
Fails, after printing the rest, when an entry has no known status
or an entry in effect lacks its description or instructions.

  --check-directory DIR   Validate a backlog directly before migration
  -h, --help              Show this help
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
    --check-directory) kwargs[check]=1 ;;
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
  if [[ -n "${kwargs[check]+defined}" && ${#args[@]} != 1 ]]; then
    warn "expected a backlog directory"
    return 1
  fi
  if ((${#args[@]} > 1)); then
    warn "expected at most one PROJECT"
    return 1
  fi
}

# Print the ID, status and description of each entry in effect
# in the PROJECT in args, or in the current directory.
# Entries are in ID order, since IDs have three digits.
run() {
  declare directory="${args[0]:-.}/.boni/instruction-backlog"
  declare entry id status
  if [[ -n "${kwargs[check]+defined}" ]]; then
    directory="${args[0]}"
  fi
  declare -i failed=0

  if ! [[ -d "${directory}" ]]; then
    warn "no backlog at '${directory}'"
    return 1
  fi

  for entry in "${directory}"/I-*; do
    [[ -e "${entry}" || -L "${entry}" ]] || continue
    if [[ ! -d "${entry}" || -L "${entry}" ||
      -L "${entry}/decisions.md" || -L "${entry}/description.md" ||
      -L "${entry}/instructions.md" ]]; then
      warn "invalid entry: ${entry}"
      return 1
    fi
    id="${entry##*/}"

    if ! [[ -f "${entry}/decisions.md" ]]; then
      warn "${id}: no decisions.md"
      failed=1
      continue
    fi
    status="$(head -n 1 -- "${entry}/decisions.md")" || return
    case "${status}" in
    'status: active' | 'status: drafted') ;;
    'status: proposed' | 'status: rejected') continue ;;
    *)
      warn "${id}: decisions.md does not start with a known status"
      failed=1
      continue
      ;;
    esac

    if ! [[ -f "${entry}/description.md" ]]; then
      warn "${id}: in effect, but no description.md"
      failed=1
      continue
    fi
    if [[ ! -f "${entry}/instructions.md" ]]; then
      warn "${id}: missing instructions.md"
      failed=1
      continue
    fi
    [[ -z "${kwargs[check]+defined}" ]] || continue
    printf '%s [%s]\n' "${id}" "${status#status: }"
    cat -- "${entry}/description.md" || return
    printf '\n'
  done

  if ((failed)); then
    return 1
  fi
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
