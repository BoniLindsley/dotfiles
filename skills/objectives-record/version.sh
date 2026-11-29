#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] [PROJECT]

Print the version of each objectives record of PROJECT,
by default the current directory, one line each:
the version, a tab, and where the record's index is.

The version is the one the index names,
"Follows the objectives-record skill, version X.Y.Z."
(before 6.5, "It follows ..." in its rules block),
or "unknown" for an index naming none.
The index is looked for:
- in git, on each branch meta/*/objectives, as objectives/OBJECTIVES.md
  or OBJECTIVES.md, in its worktree if it has one,
  or else on the branch, printed as BRANCH:PATH;
- .meta/objectives/OBJECTIVES.md, .objectives/OBJECTIVES.md
  and OBJECTIVES.md in PROJECT.
Without a record, nothing is printed.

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
  if ((${#args[@]} == 1)) && ! [[ -d "${args[0]}" ]]; then
    warn "not a directory: '${args[0]}'"
    return 1
  fi
}

# Print the version an index names, read from standard input,
# or "unknown".
# Every version from 4.0.0 names itself in this sentence,
# so this rule never changes.
index_version() {
  declare pattern='[Ff]ollows the objectives-record skill, version ([0-9]+\.[0-9]+\.[0-9]+)'
  declare version
  # Callers give a file or a string, not a pipe, so sed may stop early.
  version="$(sed -n -E "/${pattern}/{s/.*${pattern}.*/\\1/p;q;}")" || return
  printf '%s\n' "${version:-unknown}"
}

# Print a line for each record on a meta/*/objectives branch
# of the git repository holding project, if it is in one.
print_git_records() {
  declare branch worktree path version index
  declare -A worktrees=()

  git -C "${project}" rev-parse --git-dir >/dev/null 2>&1 || return 0

  while IFS=$'\t' read -r worktree branch; do
    worktrees["${branch}"]="${worktree}"
  done < <(git -C "${project}" worktree list --porcelain | awk '
    /^worktree / { w = substr($0, 10) }
    /^branch refs\/heads\// { print w "\t" substr($0, 19) }')

  while IFS= read -r branch; do
    worktree="${worktrees["${branch}"]:-}"
    for path in objectives/OBJECTIVES.md OBJECTIVES.md; do
      if [[ -n "${worktree}" ]]; then
        [[ -f "${worktree}/${path}" ]] || continue
        version="$(index_version <"${worktree}/${path}")" || return
        printf '%s\t%s\n' "${version}" "${worktree}/${path}"
      else
        git -C "${project}" cat-file -e "${branch}:${path}" 2>/dev/null ||
          continue
        index="$(git -C "${project}" show "${branch}:${path}")" || return
        version="$(index_version <<<"${index}")" || return
        printf '%s\t%s\n' "${version}" "${branch}:${path}"
      fi
      break
    done
  done < <(git -C "${project}" for-each-ref --format='%(refname:short)' \
    'refs/heads/meta/*/objectives')
}

# Print a line for each record kept in project's own directory tree.
print_directory_records() {
  declare path version
  for path in .meta/objectives/OBJECTIVES.md .objectives/OBJECTIVES.md \
    OBJECTIVES.md; do
    [[ -f "${project}/${path}" ]] || continue
    version="$(index_version <"${project}/${path}")" || return
    printf '%s\t%s\n' "${version}" "${project}/${path}"
  done
}

# Print the records of the PROJECT in args, or of the current directory.
run() {
  declare project
  project="$(realpath -- "${args[0]:-.}")" || return
  print_git_records || return
  print_directory_records || return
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
