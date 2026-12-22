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
  declare -ga harness_config_targets=() harness_config_exclusions=() run_links=()
  declare -gA harness_links=() harness_link_tools=() link_targets=()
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
    'config = .config/other .other/'
  write_harness claude-code 'command = bin/claude' 'environment = CLAUDE_KEY'
  capture read_harness_files
  assert_status 0
  assert_equal /opt/tools/claude-code/bin/claude "${harness_command}"
  assert_array harness_variables OTHER_KEY CLAUDE_KEY
  assert_array harness_config_tools other
  assert_array harness_config_targets .other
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
    'config = .config/claude .claude/ sub/file' 'config = /etc .claude/' \
    'skills = .claude/skills/' 'other = value' 'no setting'; do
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
}

test_links_are_made_relative_to_the_home_in_the_tools_state() {
  reset_harness
  persist_claude
  link_claude
  declare state="${state_dir}/tools/claude-code/.claude"
  mkdir -p -- "${HOME}/.config/claude"
  : >"${HOME}/.config/claude/settings.json"
  capture link_harness_files
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal ../.config/claude/settings.json \
    "$(readlink -- "${state}/settings.json")"
}

test_links_whose_source_is_gone_are_removed_and_others_kept() {
  reset_harness
  persist_claude
  link_claude
  declare state="${state_dir}/tools/claude-code/.claude"
  ln -s -- ../.config/claude/gone.json "${state}/gone.json"
  ln -s -- /elsewhere "${state}/mine.json"
  : >"${state}/settings.json"
  mkdir -p -- "${HOME}/.config/claude"
  : >"${HOME}/.config/claude/settings.json"
  capture link_harness_files
  assert_status 0
  assert_equal \
    "${script_name}: skipping config 'settings.json': ${state}/settings.json already exists" \
    "${errors}"
  [[ ! -L "${state}/gone.json" ]] ||
    fail "expected the link to what is gone removed"
  assert_equal /elsewhere "$(readlink -- "${state}/mine.json")"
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
    harness_config_tools=(claude-code)
    harness_config_sources=(.config/claude)
    harness_config_targets=("${target}")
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

test_system_links_are_confined_to_the_tool_and_conflicts_are_refused() {
  reset_harness
  declare line
  for line in 'link = ../file /etc/claude-code/name' 'link = file /etc/passwd' \
    'link = file /etc/claude-code/../passwd' 'link = file /etc/other/name' \
    'link = file /etc/claude-code/..' 'link = file /etc/claude-code/name extra'; do
    write_harness claude-code 'command = bin/claude' "${line}"
    capture read_harness_files
    assert_status 1
    assert_contains "${errors}" 'expected link'
  done
  write_harness claude-code 'command = bin/claude' \
    'link = a /etc/claude-code/name' 'link = a /etc/claude-code/name'
  capture read_harness_files
  assert_status 0
  capture link_harness_files
  assert_status 0
  assert_array run_links /etc/claude-code/name
  write_harness claude-code 'link = b /etc/claude-code/name'
  capture read_harness_files
  assert_status 1
  assert_contains "${errors}" 'conflicting links'
}

test_codex_as_a_tool_migrates_config_and_instructions() {
  reset_harness
  persist_claude
  project_directory="${repository}"
  mounted_tools+=(codex)
  persisted_paths+=(.codex)
  persisted_kinds[".codex"]=directory
  persisted_bases[".codex"]="${state_dir}/tools/codex"
  declare state="${state_dir}/tools/codex/.codex"
  mkdir -p -- "${state}" "${HOME}/.config/codex"
  touch -- "${HOME}/.config/codex/"{config.toml,AGENTS.md,other.toml}
  ln -s -- ../.config/codex/AGENTS.md "${state}/AGENTS.md"
  ln -s -- ../.config/codex/config.toml "${state}/config.toml"
  capture read_harness_files
  assert_status 0
  capture link_harness_files
  assert_status 0
  [[ ! -L "${state}/config.toml" ]] || fail 'old config link remains'
  assert_equal ../.agents/AGENTS.md "$(readlink -- "${state}/AGENTS.md")"
  assert_equal ../.config/codex/other.toml "$(readlink -- "${state}/other.toml")"
  printf 'local\n' >"${state}/config.toml"
  capture link_harness_files
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal local "$(<"${state}/config.toml")"
  mv -- "${state}/config.toml" "${state}/local"
  ln -s -- ../.config/codex/other "${state}/config.toml"
  capture link_harness_files
  assert_status 0
  assert_contains "${errors}" 'already links to ../.config/codex/other'
  assert_equal ../.config/codex/other "$(readlink -- "${state}/config.toml")"
}

test_home_links_preserve_local_files_and_unrelated_links() {
  reset_harness
  persist_claude
  write_harness claude-code 'command = bin/claude' \
    'link = .agents/AGENTS.md .claude/AGENTS.md' \
    'link = .agents/AGENTS.md .claude/other' \
    'link = .agents/AGENTS.md .claude/nested/instructions'
  declare state="${state_dir}/tools/claude-code/.claude"
  printf 'local\n' >"${state}/AGENTS.md"
  ln -s -- elsewhere "${state}/other"
  capture read_harness_files
  assert_status 0
  capture link_harness_files
  assert_status 0
  assert_contains "${errors}" 'AGENTS.md already exists'
  assert_contains "${errors}" 'already links to elsewhere'
  assert_equal local "$(<"${state}/AGENTS.md")"
  assert_equal elsewhere "$(readlink -- "${state}/other")"
  assert_equal ../../.agents/AGENTS.md "$(readlink -- "${state}/nested/instructions")"
}

test_home_links_require_a_directory_the_tool_persists() {
  reset_harness
  persist_claude
  write_harness claude-code 'command = bin/claude' \
    'link = .agents/AGENTS.md .claude/../other/file'
  capture read_harness_files
  assert_status 1
  write_harness claude-code 'command = bin/claude' \
    'link = .agents/AGENTS.md .other/file'
  capture read_harness_files
  assert_status 0
  capture link_harness_files
  assert_status 1
  assert_contains "${errors}" 'not inside a directory the tool persists'
}
