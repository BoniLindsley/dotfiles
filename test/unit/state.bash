# Tests of preparing the state directory, with Claude Code's state in it.
# test/run sources test/lib.bash first,
# which sets launcher and temporary_directory,
# and whose capture sets output, errors and status.
# shellcheck disable=SC2154

# shellcheck source=../../bin/dockered-claude
source -- "${launcher}" || return

# Set the state paths in temporary_directory, none of them created.
reset_state() {
  set_launcher_paths
  state_dir="${temporary_directory}/state"
  claude_state="${state_dir}/tools/claude-code/.claude"
}

test_preparing_the_state_makes_it_private_to_the_user() {
  reset_state
  capture prepare_state_directory
  assert_status 0
  [[ -d "${claude_state}/skills" ]] || fail "expected the state directories"
  assert_equal 700 "$(stat -c %a -- "${claude_state}")"
  assert_equal 700 "$(stat -c %a -- "${state_dir}/tools")"
}
