#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] [--migrate] PROJECT_ROOT

Print the version of the backlog under .boni/ or .meta/
in the project whose absolute path is PROJECT_ROOT.
Print nothing if absent. Refuse conflicting or incomplete backlogs.

  --migrate               Move a compatible 3.x backlog to .boni/
                          and print its new version, 3.3.0

PROJECT_ROOT is refused, suggesting the project's root where it can,
where it is in an objectives record's worktree:
on a branch meta/*/objectives, at .boni/objectives/NAME
or at .meta/objectives/NAME;
where it is in git but not the top of its worktree;
and, without git, where it is in .boni/objectives or .meta/objectives.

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
    --migrate) kwargs[migrate]=1 ;;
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
  declare directory="$1" path
  # Git 2.30.2 echoes --path-format=absolute as a separate line.
  path="$(git -C "${directory}" rev-parse --git-common-dir)" || return
  if [[ "${path}" != /* ]]; then
    path="${directory}/${path}"
  fi
  realpath -- "${path}"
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
# top without the objectives directory and NAME,
# if a worktree of the same repository;
# else the worktree with the trunk of meta/TRUNK/objectives checked out;
# else the main worktree.
project_root_of() {
  declare top="$1" branch="$2"
  declare common candidate trunk
  common="$(common_git_dir "${top}")" || return
  candidate="${top%/.boni/objectives/*}"
  if [[ "${candidate}" == "${top}" ]]; then
    candidate="${top%/.meta/objectives/*}"
  fi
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
# or, without git, in .boni/objectives or .meta/objectives.
check_root() {
  declare top branch root
  if top="$(git -C "${project}" rev-parse --show-toplevel 2>/dev/null)"; then
    branch="$(git -C "${top}" symbolic-ref -q --short HEAD)" || branch=
    if [[ "${branch}" == meta/*/objectives ]] ||
      [[ "${top%/*}" == */.meta/objectives ||
        "${top%/*}" == */.boni/objectives ]]; then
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
  elif [[ -e "${project}/.git" || -L "${project}/.git" ]]; then
    warn "cannot identify the Git worktree at ${project}"
    return 1
  elif [[ "${project}/" == */.meta/objectives/* ||
    "${project}/" == */.boni/objectives/* ]]; then
    root="${project}/"
    root="${root%%/.meta/objectives/*}"
    root="${root%%/.boni/objectives/*}"
    warn "'${project}' is in an objectives record;" \
      "the project root may be '${root:-/}'"
    return 1
  fi
}

# Set backlog and version from the only complete pair in project.
# Before 3.0 the marker itself held the corrections.
detect_version() {
  declare root path
  for root in "${project}/.meta" "${project}/.boni"; do
    path="${root}/instruction-backlog"
    if [[ -L "${root}" || -L "${path}" || -L "${path}.md" ||
      -L "${path}/version" ]]; then
      warn "linked backlog path under ${root}"
      return 1
    fi
    [[ -e "${path}" || -e "${path}.md" ]] || continue
    if [[ -n "${backlog}" ]]; then
      warn "backlog state in both .meta/ and .boni/, check both locations"
      return 1
    fi
    backlog="${path}"
  done
  [[ -n "${backlog}" ]] || return 0
  if [[ -f "${backlog}.md" && -s "${backlog}.md" &&
    ! -e "${backlog}" && "${backlog}" == "${project}/.meta/"* ]]; then
    version=2.1.0
    return 0
  fi
  if [[ ! -f "${backlog}.md" || -s "${backlog}.md" ||
    ! -f "${backlog}/version" ]]; then
    warn "incomplete backlog or unexpected marker at ${backlog}"
    return 1
  fi
  version="$(cat -- "${backlog}/version")" || return
  if ! [[ "${version}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    warn "invalid version at ${backlog}"
    return 1
  fi
}

# Protect the marker as well as the directory before moving either.
exclude_backlog() {
  declare common exclude tracked path rule
  if ! git -C "${project}" rev-parse --git-dir >/dev/null 2>&1; then
    [[ ! -e "${project}/.git" && ! -L "${project}/.git" ]] || return 1
    return 0
  fi
  tracked="$(
    git -C "${project}" ls-files -- .{meta,boni}/instruction-backlog{,.md}
  )" || return
  if [[ -n "${tracked}" ]]; then
    warn "tracked backlog state: ${tracked}"
    return 1
  fi
  common="$(common_git_dir "${project}")" || return
  exclude="${common}/info/exclude"
  mkdir -p -- "${common}/info" || return
  if [[ -L "${exclude}" ]]; then
    warn "linked exclude file: ${exclude}"
    return 1
  fi
  for path in .boni/instruction-backlog{/,.md}; do
    rule="/${path}"
    if ! grep -qxF -- "${rule}" "${exclude}" 2>/dev/null; then
      printf '\n%s\n' "${rule}" >>"${exclude}" || return
    fi
    if ! git -C "${project}" check-ignore -v -- "${path}" >/dev/null ||
      ! git -C "${project}" check-ignore -q -- "${path}"; then
      warn "not excluded: ${path}"
      return 1
    fi
  done
}

# A concurrent writer may have created another copy since discovery.
# mv -n succeeds when it skips a move, so check the source as well.
move_part() {
  declare source="$1" target="$2"
  mv -nT -- "${source}" "${target}" || return
  if [[ -e "${source}" || -L "${source}" ]]; then
    warn "destination exists: ${target}"
    return 1
  fi
}

# Validate with the new loader before changing the pin.
# An interruption after both renames leaves a retryable old pin.
migrate() {
  declare destination="${project}/.boni/instruction-backlog"
  declare release temporary device target_device
  case "${version}" in
  3.0.0 | 3.1.0 | 3.2.0) ;;
  3.3.0)
    if [[ "${backlog}" == "${destination}" ]]; then
      return 0
    fi
    warn "version ${version} in the old location"
    return 1
    ;;
  *)
    warn "version ${version} requires explicit conversion"
    return 1
    ;;
  esac
  release="$(dirname -- "${BASH_SOURCE[0]}")/versions/3.3.0" || return
  bash "${release}/load.sh" --check-directory "${backlog}" || return
  exclude_backlog || return
  if [[ "${backlog}" != "${destination}" ]]; then
    mkdir -p -- "${project}/.boni" || return
    device="$(stat -c %d -- "${backlog}")" || return
    target_device="$(stat -c %d -- "${project}/.boni")" || return
    if [[ "${device}" != "${target_device}" ]]; then
      warn "cannot rename across filesystems"
      return 1
    fi
    move_part "${backlog}" "${destination}" || return
    move_part "${backlog}.md" "${destination}.md" || return
  fi
  bash "${release}/load.sh" "${project}" >/dev/null || return
  temporary="$(mktemp -- "${destination}/.version.XXXXXX")" || return
  if ! printf '3.3.0\n' >"${temporary}" ||
    ! chmod --reference="${destination}/version" -- "${temporary}" ||
    ! mv -T -- "${temporary}" "${destination}/version"; then
    rm -f -- "${temporary}"
    return 1
  fi
  version=3.3.0
}

# Print the backlog version at the root in args, if there is one,
# after first-use migration when kwargs[migrate] is set.
run() {
  declare project
  declare version='' backlog=''

  project="$(realpath -- "${args[0]}")" || return
  check_root || return
  detect_version || return
  if [[ -n "${version}" ]]; then
    if [[ -n "${kwargs[migrate]+defined}" ]]; then
      migrate || return
    fi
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
