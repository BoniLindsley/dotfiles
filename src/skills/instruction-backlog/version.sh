#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] [PROJECT]

Print the version of the instruction backlog in PROJECT,
by default the current directory:
the first line of .meta/instruction-backlog/version,
or 2.1.0 where only .meta/instruction-backlog.md exists.
Without either, there is no backlog: nothing is printed.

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
  if ((${#args[@]} > 1)); then
    warn "expected at most one PROJECT"
    return 1
  fi
}

# Set version to the backlog's version in project,
# or leave it empty without a backlog.
# This rule is shared by every version, so it never changes:
# every version after 2.1.0 keeps its version in this file,
# beside an instruction-backlog.md kept empty as a marker.
detect_version() {
  declare version_file="${project}/.meta/instruction-backlog/version"
  if [[ -f "${version_file}" ]]; then
    version="$(head -n 1 -- "${version_file}")" || return
    if ! [[ "${version}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      warn "'${version_file}' does not start with a version"
      return 1
    fi
  elif [[ -f "${project}/.meta/instruction-backlog.md" ]]; then
    version=2.1.0
  fi
}

# Print the version of the backlog in the PROJECT in args,
# or in the current directory, if there is one.
run() {
  declare project="${args[0]:-.}"
  declare version=''

  detect_version || return
  if [[ -n "${version}" ]]; then
    printf '%s\n' "${version}"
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
