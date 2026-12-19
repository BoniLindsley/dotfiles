# Tests of the harness files of tools:
# reading them, and making the links they ask for.
# test/run sources test/lib.bash first,
# which sets launcher and temporary_directory,
# and whose capture sets output, errors and status.
# shellcheck disable=SC2154

# shellcheck source=../../bin/dockered-claude
source -- "${launcher}" || return

# Declare, as globals of the test's subshell,
# the state that read_harness_files and link_harness_files read and set,
# with a launcher directory, the host home and the state
# in temporary_directory, and claude-code as the harness.
reset_harness() {
  set_launcher_paths
  declare -ga mounted_tools=(claude-code) harness_variables=()
  declare -ga harness_config_tools=() harness_config_sources=()
  declare -ga harness_config_targets=()
  declare -ga harness_skills_tools=() harness_skills_targets=()
  declare -ga persisted_paths=()
  declare -gA persisted_kinds=() persisted_bases=()
  project_directory="${temporary_directory}/launcher"
  state_dir="${temporary_directory}/state"
  HOME="${temporary_directory}/home"
  agents_dir="${HOME}/.agents"
  home=/home/someone
  harness=claude-code
  harness_command=''
  mkdir -p -- "${project_directory}/tools/claude-code" "${HOME}"
  unset ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN ANTHROPIC_BASE_URL \
    ANTHROPIC_MODEL
}

# Write the lines given as arguments to the harness file of TOOL.
write_harness() {
  declare tool="$1"
  shift
  mkdir -p -- "${project_directory}/tools/${tool}"
  printf '%s\n' "$@" >"${project_directory}/tools/${tool}/harness"
}

# shellcheck disable=SC2034 # Read by read_harness_files through ${!name}.
test_claude_codes_harness_file_gives_what_the_launcher_had() {
  reset_harness
  project_directory="${repository}"
  ANTHROPIC_API_KEY=key
  ANTHROPIC_MODEL=''
  capture read_harness_files
  assert_status 0
  assert_equal /opt/tools/claude-code/bin/claude "${harness_command}"
  assert_array harness_variables ANTHROPIC_API_KEY
  assert_array harness_config_tools claude-code
  assert_array harness_config_sources .config/claude
  assert_array harness_config_targets .claude
  assert_array harness_skills_tools claude-code
  assert_array harness_skills_targets .claude/skills
}

test_a_harness_without_a_harness_file_is_refused() {
  reset_harness
  capture read_harness_files
  assert_status 1
  assert_equal "${script_name}: no harness 'claude-code': ${project_directory}/tools/claude-code/harness is missing" \
    "${errors}"
}

test_a_harness_file_without_a_command_is_refused() {
  reset_harness
  write_harness claude-code '# Nothing but a comment.'
  capture read_harness_files
  assert_status 1
  assert_equal "${script_name}: ${project_directory}/tools/claude-code/harness gives no command" \
    "${errors}"
}

# shellcheck disable=SC2034 # Read by read_harness_files through ${!name}.
test_only_the_harness_gives_the_command_but_all_their_variables_pass() {
  reset_harness
  mounted_tools=(other claude-code)
  OTHER_KEY=other
  CLAUDE_KEY=claude
  write_harness other 'command = bin/other' 'environment = OTHER_KEY' \
    'skills = .other/skills/'
  write_harness claude-code 'command = bin/claude' 'environment = CLAUDE_KEY'
  capture read_harness_files
  assert_status 0
  assert_equal /opt/tools/claude-code/bin/claude "${harness_command}"
  assert_array harness_variables OTHER_KEY CLAUDE_KEY
  assert_array harness_skills_tools other
  assert_array harness_skills_targets .other/skills
}

test_tools_without_a_harness_file_are_skipped() {
  reset_harness
  mounted_tools=(uv claude-code)
  write_harness claude-code 'command = bin/claude'
  capture read_harness_files
  assert_status 0
  assert_equal /opt/tools/claude-code/bin/claude "${harness_command}"
}

test_invalid_harness_lines_are_refused() {
  reset_harness
  declare line
  for line in 'command = /bin/claude' 'command = bin/' 'command = ../claude' \
    'environment = PATH' 'environment = 1KEY' 'config = .config/claude' \
    'config = .config/claude .claude/ extra' 'config = /etc .claude/' \
    'skills = ../skills' 'other = value' 'no setting'; do
    write_harness claude-code "${line}"
    capture read_harness_files
    [[ "${status}" == 1 && "${errors}" == *"/harness:1: "* ]] ||
      fail "expected '${line}' refused: ${status} ${errors}"
  done
}

# Persist ~/.claude for claude-code, as its home file does.
persist_claude() {
  persisted_paths=(.claude)
  persisted_kinds=([".claude"]=directory)
  persisted_bases=([".claude"]="${state_dir}/tools/claude-code")
  mkdir -p -- "${state_dir}/tools/claude-code/.claude"
}

# Ask for claude-code's links, as its harness file does.
link_claude() {
  harness_config_tools=(claude-code)
  harness_config_sources=(.config/claude)
  harness_config_targets=(.claude)
  harness_skills_tools=(claude-code)
  harness_skills_targets=(.claude/skills)
}

test_links_are_made_relative_to_the_home_in_the_tools_state() {
  reset_harness
  persist_claude
  link_claude
  declare state="${state_dir}/tools/claude-code/.claude"
  mkdir -p -- "${HOME}/.config/claude" "${agents_dir}/skills"/{review,Synced,draft}
  : >"${HOME}/.config/claude/settings.json"
  : >"${agents_dir}/skills/review/SKILL.md"
  : >"${agents_dir}/skills/Synced/SKILL.md"
  capture link_harness_files
  assert_status 0
  assert_equal \
    "${script_name}: skipping skill 'Synced': the name is reserved by Claude Code" \
    "${errors}"
  assert_equal ../../.agents/skills/review "$(readlink -- "${state}/skills/review")"
  assert_equal ../.config/claude/settings.json \
    "$(readlink -- "${state}/settings.json")"
  [[ ! -e "${state}/skills/Synced" && ! -e "${state}/skills/draft" ]] ||
    fail "expected only skills with SKILL.md linked, but Synced"
}

test_links_whose_source_is_gone_are_removed_and_others_kept() {
  reset_harness
  persist_claude
  link_claude
  declare state="${state_dir}/tools/claude-code/.claude"
  mkdir -p -- "${state}/skills"
  ln -s -- ../../.agents/skills/gone "${state}/skills/gone"
  ln -s -- /elsewhere "${state}/skills/mine"
  ln -s -- ../.config/claude/gone.json "${state}/gone.json"
  : >"${state}/settings.json"
  mkdir -p -- "${HOME}/.config/claude"
  : >"${HOME}/.config/claude/settings.json"
  capture link_harness_files
  assert_status 0
  assert_equal \
    "${script_name}: skipping config 'settings.json': ${state}/settings.json already exists" \
    "${errors}"
  [[ ! -L "${state}/skills/gone" && ! -L "${state}/gone.json" ]] ||
    fail "expected the links to what is gone removed"
  assert_equal /elsewhere "$(readlink -- "${state}/skills/mine")"
}

test_another_harness_may_have_a_skill_named_synced() {
  reset_harness
  harness_skills_tools=(other)
  harness_skills_targets=(.other/skills)
  persisted_paths=(.other)
  persisted_kinds=([".other"]=directory)
  persisted_bases=([".other"]="${state_dir}/tools/other")
  mkdir -p -- "${agents_dir}/skills/synced"
  : >"${agents_dir}/skills/synced/SKILL.md"
  capture link_harness_files
  assert_status 0
  assert_equal ../../.agents/skills/synced \
    "$(readlink -- "${state_dir}/tools/other/.other/skills/synced")"
}

test_links_outside_the_tools_persisted_directories_are_refused() {
  reset_harness
  persist_claude
  persisted_paths+=(.cache/uv .claude.json)
  persisted_kinds+=([".cache/uv"]=directory [".claude.json"]=file)
  persisted_bases+=(
    [".cache/uv"]="${state_dir}/tools/uv"
    [".claude.json"]="${state_dir}/tools/claude-code"
  )
  declare target
  for target in .cache/uv .claude.json .claudette .config; do
    harness_skills_tools=(claude-code)
    harness_skills_targets=("${target}")
    capture link_harness_files
    assert_status 1
    assert_equal "${script_name}: ${project_directory}/tools/claude-code/harness: cannot link into ${home}/${target}: it is not inside a directory the tool persists" \
      "${errors}"
  done
}

test_each_harness_file_of_the_launcher_reads_as_its_tools_harness() {
  reset_harness
  project_directory="${repository}"
  declare file
  for file in "${repository}"/tools/*/harness; do
    harness="${file%/harness}"
    harness="${harness##*/}"
    mounted_tools=("${harness}")
    harness_command=''
    capture read_harness_files
    assert_status 0
    [[ "${harness_command}" == "/opt/tools/${harness}/"?* ]] ||
      fail "expected a command of ${harness}: ${harness_command}"
  done
}
