#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] PROJECT_ROOT

Print the version of the instruction backlog of the project
whose root is PROJECT_ROOT, an absolute path:
the first line of .meta/instruction-backlog/version,
or 2.1.0 where only .meta/instruction-backlog.md exists.
Without either, there is no backlog: nothing is printed.

PROJECT_ROOT is refused, suggesting the project's root where it can,
where it is in an objectives record's worktree:
on a branch meta/*/objectives, or at .meta/objectives/NAME;
where it is in git but not the top of its worktree;
and, without git, where it is in .meta/objectives.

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
  if [[ -n "${kwargs[help]+defined}" ]]; then
    return
  fi
  if ((${#args[@]} != 1)); then
    warn "expected one PROJECT_ROOT"
    return 1
  fi
  validate_root "${args[0]}" || return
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

# Print the absolute path of the common git directory of directory.
common_git_dir() {
  declare directory="$1"
  git -C "${directory}" rev-parse --path-format=absolute --git-common-dir
}

# Succeed where directory is the top of a worktree
# of the repository whose common git directory is common.
is_worktree_of() {
  declare directory="$1" common="$2"
  declare top directory_common
  top="$(git -C "${directory}" rev-parse --show-toplevel 2>/dev/null)" ||
    return
  [[ "${top}" == "${directory}" ]] || return
  directory_common="$(common_git_dir "${directory}")" || return
  [[ "${directory_common}" == "${common}" ]]
}

# Print the root of the project whose record's worktree is top,
# or nothing where none is found:
# top without /.meta/objectives/NAME, if a worktree of the same repository;
# else the worktree with the trunk of meta/TRUNK/objectives checked out;
# else the main worktree.
project_root_of() {
  declare top="$1" branch="$2"
  declare common candidate trunk
  common="$(common_git_dir "${top}")" || return
  candidate="${top%/.meta/objectives/*}"
  if [[ "${candidate}" != "${top}" ]] &&
    is_worktree_of "${candidate}" "${common}"; then
    printf '%s\n' "${candidate}"
    return
  fi
  if [[ "${branch}" == meta/*/objectives ]]; then
    trunk="${branch#meta/}"
    trunk="${trunk%/objectives}"
  fi
  # The worktree on the trunk, else the first listed, which is the main one,
  # unless it is bare.
  git -C "${top}" worktree list --porcelain | awk -v trunk="${trunk:-}" '
    /^worktree / { w = substr($0, 10); if (first == "") first = w }
    /^bare$/ && w == first { first = "-" }
    trunk != "" && $0 == "branch refs/heads/" trunk { found = w }
    END {
      if (found != "") print found
      else if (first != "-") print first
    }'
}

# Refuse project where it is not a project's root:
# in a record's worktree, below the top of its worktree,
# or, without git, in .meta/objectives.
check_root() {
  declare top branch root
  if top="$(git -C "${project}" rev-parse --show-toplevel 2>/dev/null)"; then
    branch="$(git -C "${top}" symbolic-ref -q --short HEAD)" || branch=
    if [[ "${branch}" == meta/*/objectives ]] ||
      [[ "${top%/*}" == */.meta/objectives ]]; then
      root="$(project_root_of "${top}" "${branch}")" || return
      if [[ -n "${root}" ]]; then
        warn "'${project}' is in the worktree of an objectives record;" \
          "the project root may be '${root}'"
      else
        warn "'${project}' is in the worktree of an objectives record"
      fi
      return 1
    fi
    if [[ "${top}" != "${project}" ]]; then
      warn "'${project}' is not the top of its worktree, '${top}'"
      return 1
    fi
  elif [[ "${project}/" == */.meta/objectives/* ]]; then
    root="${project}/"
    root="${root%%/.meta/objectives/*}"
    warn "'${project}' is in an objectives record;" \
      "the project root may be '${root:-/}'"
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

# Print the version of the backlog of the PROJECT_ROOT in args,
# if there is one.
run() {
  declare project
  declare version=''

  project="$(realpath -- "${args[0]}")" || return
  check_root || return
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
