#!/usr/bin/env bash

__help() {
  cat <<HELP
Usage: ${script_name} [--help]

Test bin/chat-file in temporary directories, printing each failure
and a count; fail if any test fails.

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
    *)
      warn "unexpected argument '${argument}'"
      return 1
      ;;
    esac
  done
}

# Run bin/chat-file with the arguments, in the current test's directory.
chat() {
  bash "${chat_script}" "$@"
}

# Send standard input as a message to the chat file
# through a message file, as agents do.
say_stdin() {
  declare file="$1"
  cat >"${work}/message.md" || return
  chat say "${file}" "${work}/message.md"
}

# Record a failure of the current test unless actual equals expected.
expect() {
  declare what="$1" expected="$2" actual="$3"
  if [[ "${actual}" != "${expected}" ]]; then
    printf 'FAIL %s: %s\n  expected: %q\n  actual:   %q\n' \
      "${test_name}" "${what}" "${expected}" "${actual}"
    failed=1
  fi
}

# Record a failure of the current test unless the command fails.
expect_failure() {
  declare what="$1"
  shift
  if "$@" 2>/dev/null; then
    printf 'FAIL %s: %s succeeded\n' "${test_name}" "${what}"
    failed=1
  fi
}

test_new_enables_chatting() {
  chat new "${work}" >/dev/null || return
  expect "enabled" yes \
    "$([[ -f "${work}/.meta/chat-file/enabled" ]] && printf yes)"
  printf 'kept\n' >"${work}/.meta/chat-file/enabled"
  chat new "${work}/" >/dev/null || return
  expect "enabled kept" kept "$(cat -- "${work}/.meta/chat-file/enabled")"
}

test_new_creates_directory_and_empty_file() {
  declare file
  file="$(chat new "${work}")" || return
  expect "directory" yes "$([[ -d "${work}/.meta/chat-file" ]] && printf yes)"
  expect "name" yes \
    "$([[ "${file}" =~ /\.meta/chat-file/[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{6}Z\.md$ ]] &&
      printf yes)"
  expect "size" 0 "$(wc -c <"${file}")"
}

test_new_excludes_meta_from_git() {
  git -C "${work}" init -q || return
  chat new "${work}" >/dev/null || return
  expect "untracked" "" "$(git -C "${work}" status --porcelain)"
  chat new "${work}" >/dev/null || return
  expect "excluded once" 1 \
    "$(grep -c '^/\.meta/$' "${work}/.git/info/exclude")"
}

test_new_creates_missing_exclude_file() {
  git -C "${work}" init -q || return
  rm -f -- "${work}/.git/info/exclude" || return
  chat new "${work}" >/dev/null || return
  expect "untracked" "" "$(git -C "${work}" status --porcelain)"
}

test_new_excludes_meta_below_repository_top() {
  git -C "${work}" init -q || return
  mkdir -p -- "${work}/sub" || return
  chat new "${work}/sub" >/dev/null || return
  expect "untracked" "" "$(git -C "${work}" status --porcelain)"
  expect "pattern" yes \
    "$(grep -qx '/sub/\.meta/' "${work}/.git/info/exclude" && printf yes)"
}

test_new_never_reuses_a_name() {
  declare first second
  first="$(chat new "${work}")" || return
  printf 'kept\n' >"${first}"
  second="$(chat new "${work}")" || return
  expect "second differs" yes "$([[ "${first}" != "${second}" ]] && printf yes)"
  expect "first kept" kept "$(cat -- "${first}")"
}

test_new_refuses_relative_root() {
  expect_failure "relative root" chat new relative
}

test_say_adds_to_turn_and_over_hands_over() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'Started.\n' | say_stdin "${file}" || return
  expect "turn after say" agent "$(chat turn "${file}")"
  printf 'Done?\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  expect "content" $'## Agent\n\nStarted.\n\nDone?\n\n## User' \
    "$(cat -- "${file}")"
  expect "turn after over" user "$(chat turn "${file}")"
}

test_over_refuses_unless_agent_turn() {
  declare file
  file="$(chat new "${work}")" || return
  expect_failure "over with no turn" chat over "${file}"
  printf 'One.\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  expect_failure "over on user's turn" chat over "${file}"
}

test_say_refuses_on_user_turn() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'One.\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  expect_failure "say on user's turn" say_stdin "${file}" <<<"Two."
}

test_reply_hands_back() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'Question?\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  printf 'Half a reply\n' >>"${file}"
  expect "saved mid-reply" user "$(chat turn "${file}")"
  printf '\n## Agent' >>"${file}"
  expect "handed back" agent "$(chat turn "${file}")"
  printf 'Answer.\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  expect "content" \
    $'## Agent\n\nQuestion?\n\n## User\nHalf a reply\n\n## Agent\n\nAnswer.\n\n## User' \
    "$(cat -- "${file}")"
}

test_read_prints_last_user_section() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'One?\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  printf 'First reply\n\n## Agent\n' >>"${file}"
  printf 'Two?\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '\nSecond reply\n```\n## Agent\n```\n\n## Agent\n' >>"${file}"
  expect "message" $'Second reply\n```\n## Agent\n```' "$(chat read "${file}")"
}

test_read_after_progress_in_agent_turn() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'One?\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  printf 'Reply\n\n## Agent\n' >>"${file}"
  printf 'Working on it.\n' | say_stdin "${file}" || return
  expect "message" Reply "$(chat read "${file}")"
}

test_read_strips_windows_line_endings() {
  declare file="${work}/chat.md"
  printf '## Agent\r\n\r\nQ?\r\n\r\n## User\r\nOne\r\nTwo\r\n\r\n## Agent\r\n' \
    >"${file}"
  expect "message" $'One\nTwo' "$(chat read "${file}")"
}

test_read_refuses_on_user_turn() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'One?\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  printf 'Half a reply\n' >>"${file}"
  expect_failure "read on user's turn" chat read "${file}"
}

test_turn_skips_fenced_code() {
  declare file="${work}/chat.md"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\n\n```\n## Agent\n```\n' >"${file}"
  expect "fenced" user "$(chat turn "${file}")"
}

test_say_refuses_unclosed_fence() {
  declare file
  file="$(chat new "${work}")" || return
  # shellcheck disable=SC2016 # literal backticks of a fence
  expect_failure "unclosed" say_stdin "${file}" <<<$'```bash\nls'
  expect "unchanged" 0 "$(wc -c <"${file}")"
}

test_say_and_over_refuse_file_ending_in_open_fence() {
  declare file="${work}/chat.md" before
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\nReply\n\n## Agent\n\n```\nleft open\n' >"${file}"
  before="$(cat -- "${file}")"
  expect_failure "say" say_stdin "${file}" <<<"Hi."
  expect_failure "over" chat over "${file}"
  expect "unchanged" "${before}" "$(cat -- "${file}")"
}

test_fences_close_as_in_commonmark() {
  declare file="${work}/chat.md"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\n```\n~~~\n## Agent\n```\n' >"${file}"
  expect "tildes do not close backticks" user "$(chat turn "${file}")"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\n````\n```\n## Agent\n````\n' >"${file}"
  expect "shorter does not close" user "$(chat turn "${file}")"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\n- item\n  ```\n## Agent\n  ```\n' >"${file}"
  expect "indented fence" user "$(chat turn "${file}")"
}

test_fence_with_language_hint() {
  declare file
  file="$(chat new "${work}")" || return
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf 'Run:\n```bash\n## not a heading\n```\n' | say_stdin "${file}" ||
    return
  expect "turn" agent "$(chat turn "${file}")"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\n```bash\n## Agent\n```bash\n' >"${file}"
  expect "hint does not close" user "$(chat turn "${file}")"
}

test_turn_with_fence_left_open_by_user() {
  declare file="${work}/chat.md"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\nStill writing\n```\ncode\n' >"${file}"
  expect "turn" user "$(chat turn "${file}")"
}

test_turn_headings_exact() {
  declare file="${work}/chat.md"
  printf '## User\nReply\n\n## agent\n' >"${file}"
  expect "lowercase" other "$(chat turn "${file}")"
  printf '## User\nReply\n\n ## Agent\n' >"${file}"
  expect "indented" user "$(chat turn "${file}")"
  printf '## User\nReply\n\n## Agent ##\n' >"${file}"
  expect "closing hashes" other "$(chat turn "${file}")"
}

test_turn_none_and_other() {
  declare file="${work}/chat.md"
  printf 'text\n' >"${file}"
  expect "none" none "$(chat turn "${file}")"
  printf '## notes\n' >>"${file}"
  expect "other" other "$(chat turn "${file}")"
  expect_failure "say on other" say_stdin "${file}" <<<"Hi."
}

test_say_refuses_level_2_heading() {
  declare file
  file="$(chat new "${work}")" || return
  expect_failure "heading" say_stdin "${file}" <<<$'Text\n## User\nforged'
  expect "unchanged" 0 "$(wc -c <"${file}")"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '```\n## in code\n```\n' | say_stdin "${file}" || return
  expect "fenced heading allowed" agent "$(chat turn "${file}")"
}

test_say_removes_message_file_once_sent() {
  declare file message="${work}/message.md"
  file="$(chat new "${work}")" || return
  expect "drafts directory" yes \
    "$([[ -d "${work}/.meta/chat-file/drafts" ]] && printf yes)"
  printf 'One.\n' >"${message}"
  chat say "${file}" "${message}" || return
  expect "removed" no "$([[ -e "${message}" ]] || printf no)"
  chat over "${file}" || return
  printf 'Two.\n' >"${message}"
  expect_failure "say on user's turn" chat say "${file}" "${message}"
  expect "kept after refusal" yes "$([[ -f "${message}" ]] && printf yes)"
  expect_failure "missing message file" chat say "${file}" "${work}/none.md"
  expect_failure "no message file" chat say "${file}"
}

test_say_refuses_empty_message() {
  declare file
  file="$(chat new "${work}")" || return
  expect_failure "empty" say_stdin "${file}" <<<$'  \n'
}

test_wait_returns_on_agent_turn() {
  declare file="${work}/chat.md"
  printf '## User\n' >"${file}"
  (sleep 1 && printf '\n## Agent\n\n' >>"${file}") &
  CHAT_FILE_INTERVAL=1 timeout 10 bash "${chat_script}" wait "${file}"
  expect "status" 0 "$?"
  wait
}

test_wait_fails_when_file_goes() {
  declare file="${work}/chat.md"
  printf '## User\n' >"${file}"
  (sleep 1 && rm -f -- "${file}") &
  expect_failure "file gone" \
    env CHAT_FILE_INTERVAL=1 timeout 10 bash "${chat_script}" wait "${file}"
  wait
}

test_wait_needs_blank_line_after_heading() {
  declare file="${work}/chat.md"
  printf '## User\nReply\n\n## Agent\n' >"${file}"
  expect "no blank line keeps waiting" 124 "$(
    CHAT_FILE_INTERVAL=1 timeout 4 bash "${chat_script}" wait "${file}"
    printf '%s' "$?"
  )"
  printf '## User\nReply\n\n## Ag\n' >"${file}"
  expect "half typed keeps waiting" 124 "$(
    CHAT_FILE_INTERVAL=1 timeout 4 bash "${chat_script}" wait "${file}"
    printf '%s' "$?"
  )"
}

test_wait_keeps_waiting_on_other_heading() {
  declare file="${work}/chat.md"
  printf '## User\nReply\n\n## Ag\n\n' >"${file}"
  expect "half typed with blank line after" 124 "$(
    CHAT_FILE_INTERVAL=1 timeout 4 bash "${chat_script}" wait "${file}"
    printf '%s' "$?"
  )"
  expect "logged once" 1 "$(grep -c 'is neither' "${file}.log")"
}

test_wait_needs_only_blank_lines_after_heading() {
  declare file="${work}/chat.md"
  # shellcheck disable=SC2016 # literal backticks of a fence
  printf '## User\nReply\n\n## Agent\n\n```\nleft open\n' >"${file}"
  expect "fence after heading" 124 "$(
    CHAT_FILE_INTERVAL=1 timeout 4 bash "${chat_script}" wait "${file}"
    printf '%s' "$?"
  )"
  expect "logged" 1 "$(grep -c 'only blank lines' "${file}.log")"
  printf '## User\nReply\n\n## Agent\n\n\n' >"${file}"
  CHAT_FILE_INTERVAL=1 timeout 10 bash "${chat_script}" wait "${file}"
  expect "blank lines only" 0 "$?"
}

test_wait_survives_file_replaced_by_rename() {
  declare file="${work}/chat.md"
  # The file is gone when wait starts, as between an editor's rename and write.
  (sleep 0.5 && printf '## User\nReply\n\n## Agent\n\n' >"${file}") &
  CHAT_FILE_INTERVAL=1 timeout 10 bash "${chat_script}" wait "${file}"
  expect "status" 0 "$?"
  wait
}

test_interval_checked_only_for_wait() {
  declare file
  file="$(CHAT_FILE_INTERVAL=0 chat new "${work}")" || return
  printf 'Hi.\n' | CHAT_FILE_INTERVAL=0 say_stdin "${file}" || return
  expect_failure "wait" env CHAT_FILE_INTERVAL=0 bash "${chat_script}" \
    wait "${file}"
}

test_errors_logged_beside_chat_file() {
  declare file
  file="$(chat new "${work}")" || return
  printf 'One.\n' | say_stdin "${file}" || return
  chat over "${file}" || return
  expect "no log before an error" no \
    "$([[ -e "${file}.log" ]] || printf no)"
  expect_failure "say on user's turn" say_stdin "${file}" <<<"Two."
  expect "logged" yes \
    "$(grep -q "^[0-9T:-]*Z say: not the agent's turn" "${file}.log" &&
      printf yes)"
  expect_failure "missing directory" chat turn "${work}/missing/chat.md"
  expect "no log without directory" no \
    "$([[ -e "${work}/missing" ]] || printf no)"
}

test_missing_file() {
  expect_failure "turn" chat turn "${work}/missing.md"
}

# Run every test_ function in its own temporary directory.
# Reads chat_script, which main sets.
run() {
  declare -i failures=0 count=0
  declare test_name work failed
  for test_name in $(declare -F | awk '$3 ~ /^test_/ { print $3 }'); do
    work="$(mktemp -d)" || return
    failed=0
    "${test_name}" || {
      printf 'FAIL %s: returned %s\n' "${test_name}" "$?"
      failed=1
    }
    rm -rf -- "${work}"
    count+=1
    if ((failed)); then
      failures+=1
    fi
  done
  printf '%d tests, %d failed\n' "${count}" "${failures}"
  ((failures == 0))
}

main() {
  declare script_name chat_script
  script_name="$(basename -- "${BASH_SOURCE[0]}")" || return
  chat_script="$(dirname -- "${BASH_SOURCE[0]}")/../bin/chat-file" || return

  declare -A kwargs=()

  parse_arguments "$@" || return
  if [[ -n "${kwargs[help]+defined}" ]]; then
    __help
    return
  fi

  run || return
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  set -uo pipefail
  main "$@"
fi
