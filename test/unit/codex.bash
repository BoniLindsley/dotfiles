# Tests of the codex tool's start script.
# test/run sources test/lib.bash first,
# which sets repository and temporary_directory,
# and whose capture sets output, errors and status.
# shellcheck disable=SC2154

start_script="${repository}/tools/codex/bin/codex"

# Install the start script as bin/codex of a prefix in temporary_directory,
# with a package at libexec/codex whose bin/codex prints its arguments,
# one per line, and set prefix to that prefix.
install_start_script() {
  prefix="${temporary_directory}/prefix"
  mkdir -p -- "${prefix}/bin" "${prefix}/libexec/codex/bin"
  cp -- "${start_script}" "${prefix}/bin/codex"
  printf '#!/bin/sh\nprintf "%%s\\n" "$@"\n' >"${prefix}/libexec/codex/bin/codex"
  chmod 755 -- "${prefix}/libexec/codex/bin/codex"
}

# Fail unless the start script, given ARGUMENT...,
# starts Codex with EXPECTED, its arguments one per line.
assert_codex_gets() {
  declare expected="$1"
  shift
  capture "${prefix}/bin/codex" "$@"
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal "${expected}" "${output}"
}

test_the_start_script_passes_every_argument_after_the_profile() {
  install_start_script
  assert_codex_gets $'--profile\ndefault\n--help\ntwo words\n--' \
    --help 'two words' --
}

test_the_profile_is_given_without_arguments() {
  install_start_script
  assert_codex_gets $'--profile\ndefault'
}

test_the_profile_is_given_to_runtime_commands() {
  install_start_script
  assert_codex_gets $'--profile\ndefault\nexec\n--json' exec --json
  assert_codex_gets $'--profile\ndefault\nmcp\nlist' mcp list
  assert_codex_gets $'--profile\ndefault\ndebug\nprompt-input' \
    debug prompt-input
}

test_a_profile_given_in_any_form_is_left_alone() {
  install_start_script
  assert_codex_gets $'-p\nmine' -p mine
  assert_codex_gets -pmine -pmine
  assert_codex_gets $'exec\n--profile\nmine' exec --profile mine
  assert_codex_gets --profile=mine --profile=mine
}

test_a_profile_after_a_double_dash_is_no_profile() {
  install_start_script
  assert_codex_gets $'--profile\ndefault\nexec\n--\n-p' exec -- -p
}

test_commands_that_refuse_a_profile_get_none() {
  install_start_script
  assert_codex_gets $'login\nstatus' login status
  assert_codex_gets $'app-server\ndaemon\nstart' app-server daemon start
  assert_codex_gets $'debug\nmodels' debug models
  assert_codex_gets debug debug
}

test_the_start_script_finds_the_package_through_a_link() {
  install_start_script
  ln -s -- "${prefix}/bin/codex" "${temporary_directory}/codex"
  capture "${temporary_directory}/codex" --version
  assert_status 0
  assert_equal $'--profile\ndefault\n--version' "${output}"
}
