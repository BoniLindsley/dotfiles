# Tests of preparing the state directory.
# test/run sources test/lib.bash first,
# which sets launcher and temporary_directory,
# and whose capture sets output, errors and status.
# shellcheck disable=SC2154

# shellcheck source=../../bin/dockered-claude
source -- "${launcher}" || return

# Set the state directory in temporary_directory, not created.
reset_state() {
  set_launcher_paths
  state_dir="${temporary_directory}/state"
}

test_preparing_the_state_makes_only_it_private_to_the_user() {
  reset_state
  capture prepare_state_directory
  assert_status 0
  [[ -d "${state_dir}" ]] || fail "expected the state directory"
  assert_equal 700 "$(stat -c %a -- "${state_dir}")"
  assert_equal '' "$(ls -A -- "${state_dir}")"
}
