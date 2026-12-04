#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help] [--stat] SKILL [VERSION]

Show what a release of a versioned skill changed
from the release before it.
Each release is kept in full in the skill's versions/VERSION/,
so the release before VERSION is the next lower version there.

SKILL is the name of a skill in this repository's src/skills,
or, when it holds a slash, the path to a skill directory,
such as a draft in .meta/drafts/skills/.
VERSION defaults to the newest release of SKILL.

  -h, --help              Show this help
      --stat              Show only how many lines each file changed

Environment:
  AGENTS_SKILLS_DIR       Skills directory to find SKILL in
                          (default: ${repository_root}/src/skills)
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
    --stat) kwargs[stat]=1 ;;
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
    return 0
  fi
  if ((${#args[@]} < 1 || ${#args[@]} > 2)); then
    warn "expected SKILL and at most one VERSION"
    return 1
  fi
}

# Print the releases in versions_dir, oldest first, one per line.
# Only directories named as versions count,
# so that other files kept there are not taken for releases.
list_releases() {
  declare directory name
  for directory in "${versions_dir}"/*/; do
    name="${directory%/}"
    name="${name##*/}"
    if [[ "${name}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      printf '%s\n' "${name}"
    fi
  done | sort -V
}

# Set version and previous to the release to show,
# VERSION in args or else the newest,
# and the release before it.
choose_releases() {
  declare -a releases=()
  declare -i index
  mapfile -t releases < <(list_releases) || return
  if ((${#releases[@]} == 0)); then
    warn "no releases in ${versions_dir}"
    return 1
  fi

  version="${args[1]:-${releases[-1]}}"
  for index in "${!releases[@]}"; do
    [[ "${releases[index]}" == "${version}" ]] || continue
    if ((index == 0)); then
      warn "no release before ${version} in ${versions_dir}"
      return 1
    fi
    previous="${releases[index - 1]}"
    return 0
  done
  warn "no release ${version} in ${versions_dir}"
  return 1
}

# Show the release of the SKILL in args, VERSION in args or the newest,
# against the release before it; kwargs[stat] shows only counts.
run() {
  declare skill_dir versions_dir version previous
  if [[ "${args[0]}" == */* ]]; then
    skill_dir="${args[0]}"
  else
    skill_dir="${AGENTS_SKILLS_DIR:-${repository_root}/src/skills}/${args[0]}"
  fi
  versions_dir="${skill_dir%/}/versions"
  if [[ ! -d "${versions_dir}" ]]; then
    warn "not a versioned skill: ${skill_dir}"
    return 1
  fi
  choose_releases || return

  declare -a diff_args=(--no-index)
  if [[ -n "${kwargs[stat]+defined}" ]]; then
    diff_args+=(--stat)
  fi
  # Diff from inside versions/ so that files are named
  # by release and path, as in {7.1.0 => 7.2.0}/instructions.md.
  # git diff --no-index exits with 1 when the files differ,
  # so a failed cd exits with 2, as git does on trouble.
  declare -i status=0
  (
    cd -- "${versions_dir}" || exit 2
    git diff "${diff_args[@]}" -- "${previous}" "${version}"
  ) || status=$?
  ((status < 2))
}

main() {
  declare script_name
  script_name="$(basename -- "${BASH_SOURCE[0]}")" || return
  declare script_dir repository_root
  script_dir="$(dirname -- "${BASH_SOURCE[0]}")" || return
  repository_root="$(cd -- "${script_dir}/.." && pwd)" || return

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
