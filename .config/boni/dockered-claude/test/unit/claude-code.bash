# Tests of the claude-code tool: its start script and its revision.
# test/run sources test/lib.bash first,
# which sets repository and temporary_directory,
# and whose capture sets output, errors and status.
# shellcheck disable=SC2154

start_script="${repository}/tools/claude-code/bin/claude"

# shellcheck source=../../tools/claude-code/bin/claude
source -- "${start_script}" || return

# Set the paths that the start script's main would declare,
# with HOME in temporary_directory, holding ~/.agents/skills.
reset_start() {
  script_name=claude
  HOME="${temporary_directory}/home"
  skills="${HOME}/.claude/skills"
  mkdir -p -- "${HOME}/.agents/skills"
}

# Make the skills NAME... in ~/.agents/skills.
add_skills() {
  declare name
  for name in "$@"; do
    mkdir -p -- "${HOME}/.agents/skills/${name}"
    : >"${HOME}/.agents/skills/${name}/SKILL.md"
  done
}

test_skills_are_linked_relative_to_the_home() {
  reset_start
  add_skills review
  mkdir -p -- "${HOME}/.agents/skills/draft"
  capture link_agent_skills
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal ../../.agents/skills/review "$(readlink -- "${skills}/review")"
  [[ ! -e "${skills}/draft" ]] || fail "expected only skills with SKILL.md linked"
}

test_a_skill_named_synced_is_skipped_in_any_case() {
  reset_start
  add_skills Synced
  mkdir -p -- "${skills}/synced"
  capture link_agent_skills
  assert_status 0
  assert_equal \
    "claude: skipping skill 'Synced': the name is reserved by Claude Code" \
    "${errors}"
  [[ ! -e "${skills}/Synced" && ! -L "${skills}/synced" ]] ||
    fail "expected synced neither linked nor replaced"
}

test_links_to_skills_gone_are_removed_and_others_kept() {
  reset_start
  add_skills kept
  mkdir -p -- "${skills}"
  ln -s -- ../../.agents/skills/gone "${skills}/gone"
  ln -s -- ../../.agents/skills/kept "${skills}/kept"
  ln -s -- /elsewhere "${skills}/mine"
  : >"${skills}/file"
  capture link_agent_skills
  assert_status 0
  assert_equal '' "${errors}"
  [[ ! -L "${skills}/gone" ]] || fail "expected the link to a skill gone removed"
  assert_equal ../../.agents/skills/kept "$(readlink -- "${skills}/kept")"
  assert_equal /elsewhere "$(readlink -- "${skills}/mine")"
  [[ -f "${skills}/file" ]] || fail "expected the file kept"
}

test_a_skill_is_skipped_where_something_else_is() {
  reset_start
  add_skills linked file
  mkdir -p -- "${skills}"
  ln -s -- /elsewhere "${skills}/linked"
  : >"${skills}/file"
  capture link_agent_skills
  assert_status 0
  assert_equal "claude: skipping skill 'file': ${skills}/file already exists
claude: skipping skill 'linked': ${skills}/linked already links to /elsewhere" \
    "${errors}"
  assert_equal /elsewhere "$(readlink -- "${skills}/linked")"
}

test_links_are_removed_without_skills_to_link() {
  reset_start
  rmdir -- "${HOME}/.agents/skills"
  mkdir -p -- "${skills}"
  ln -s -- ../../.agents/skills/gone "${skills}/gone"
  capture link_agent_skills
  assert_status 0
  [[ ! -L "${skills}/gone" ]] || fail "expected the link to a skill gone removed"
}

test_a_link_made_meanwhile_by_another_start_is_no_error() {
  reset_start
  add_skills review
  # Another start makes the link just before this one does.
  # shellcheck disable=SC2329 # Called by link_skill.
  ln() {
    command ln -s -- ../../.agents/skills/review "${skills}/review"
    command ln "$@"
  }
  capture link_agent_skills
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal ../../.agents/skills/review "$(readlink -- "${skills}/review")"
}

test_a_link_that_cannot_be_made_fails_after_the_others() {
  reset_start
  add_skills first second
  # shellcheck disable=SC2329 # Called by link_skill.
  ln() {
    [[ "${*: -1}" != */first ]] || return 1
    command ln "$@"
  }
  capture link_agent_skills
  assert_status 1
  assert_contains "${errors}" "claude: cannot link skill 'first'"
  assert_equal ../../.agents/skills/second "$(readlink -- "${skills}/second")"
}

# Install the start script as bin/claude in a prefix in temporary_directory,
# with a libexec/claude that prints its arguments, one per line,
# and set prefix to that prefix.
install_start_script() {
  prefix="${temporary_directory}/prefix"
  mkdir -p -- "${prefix}/bin" "${prefix}/libexec"
  cp -- "${start_script}" "${prefix}/bin/claude"
  printf '#!/bin/sh\nprintf "%%s\\n" "$@"\n' >"${prefix}/libexec/claude"
  chmod 755 -- "${prefix}/libexec/claude"
}

test_the_start_script_links_the_skills_and_passes_every_argument() {
  reset_start
  add_skills review
  install_start_script
  capture env HOME="${HOME}" "${prefix}/bin/claude" --help 'two words' --
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal $'--help\ntwo words\n--' "${output}"
  assert_equal ../../.agents/skills/review "$(readlink -- "${skills}/review")"
}

test_the_start_script_starts_claude_code_when_linking_fails() {
  reset_start
  add_skills review
  install_start_script
  : >"${HOME}/.claude"
  capture env HOME="${HOME}" "${prefix}/bin/claude" --version
  assert_status 0
  assert_contains "${errors}" \
    'claude: not every skill is linked; starting Claude Code anyway'
  assert_equal --version "${output}"
}

test_the_dockerfile_and_latest_version_give_the_same_revision() {
  declare directory="${repository}/tools/claude-code" line
  declare dockerfile_revision='' script_revision=''
  while IFS= read -r line; do
    [[ "${line}" != 'ARG REVISION='* ]] || dockerfile_revision="${line#*=}"
  done <"${directory}/Dockerfile"
  while IFS= read -r line; do
    [[ "${line}" != 'revision='* ]] || script_revision="${line#*=}"
  done <"${directory}/latest-version"
  [[ -n "${dockerfile_revision}" ]] || fail "expected ARG REVISION= in the Dockerfile"
  assert_equal "${dockerfile_revision}" "${script_revision}"
}
