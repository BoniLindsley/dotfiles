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

test_the_start_script_passes_every_argument_to_the_package() {
  install_start_script
  capture "${prefix}/bin/codex" --help 'two words' --
  assert_status 0
  assert_equal '' "${errors}"
  assert_equal $'--help\ntwo words\n--' "${output}"
}

test_the_start_script_finds_the_package_through_a_link() {
  install_start_script
  ln -s -- "${prefix}/bin/codex" "${temporary_directory}/codex"
  capture "${temporary_directory}/codex" --version
  assert_status 0
  assert_equal --version "${output}"
}
