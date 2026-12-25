#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] PROJECT_ROOT

Print the version of each objectives record of the project
whose root is PROJECT_ROOT, an absolute path, one line each:
the version, a tab, and where the record's index is.

The version is the one the index names,
"Follows the objectives-record skill, version X.Y.Z."
(before 6.5, "It follows ..." in its rules block),
or "unknown" for an index naming none.
The index is looked for:
- in git, on each branch meta/*/objectives, as objectives/OBJECTIVES.md
  or OBJECTIVES.md, in its worktree if it has one,
  or else on the branch, printed as BRANCH:PATH;
- .boni/objectives/OBJECTIVES.md, .meta/objectives/OBJECTIVES.md,
  .objectives/OBJECTIVES.md and OBJECTIVES.md in PROJECT_ROOT.
Without a record, nothing is printed.

PROJECT_ROOT is refused, suggesting the project's root where it can,
where it is in a record's worktree:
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

# Print a line for each record on a meta/*/objectives branch
# of the git repository holding project, if it is in one.
print_git_records() {
  declare branch worktree path version index found
  declare -A worktrees=()

  git -C "${project}" rev-parse --git-dir >/dev/null 2>&1 || return 0

  while IFS=$'\t' read -r worktree branch; do
    worktrees["${branch}"]="${worktree}"
  done < <(git -C "${project}" worktree list --porcelain | awk '
    /^worktree / { w = substr($0, 10) }
    /^branch refs\/heads\// { print w "\t" substr($0, 19) }')

  while IFS= read -r branch; do
    worktree="${worktrees["${branch}"]:-}"
    found=''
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
      found=1
      break
    done
    if [[ -z "${found}" ]]; then
      warn "no readable index for ${branch}, check worktree registration"
      return 1
    fi
  done < <(git -C "${project}" for-each-ref --format='%(refname:short)' \
    'refs/heads/meta/*/objectives')
}

# Print a line for each record kept in project's own directory tree.
print_directory_records() {
  declare path version
  for path in .boni/objectives/OBJECTIVES.md .meta/objectives/OBJECTIVES.md \
    .objectives/OBJECTIVES.md OBJECTIVES.md; do
    [[ -f "${project}/${path}" ]] || continue
    version="$(index_version <"${project}/${path}")" || return
    printf '%s\t%s\n' "${version}" "${project}/${path}"
  done
}

# Print the records of the PROJECT_ROOT in args.
run() {
  declare project
  project="$(realpath -- "${args[0]}")" || return
  check_root || return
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
