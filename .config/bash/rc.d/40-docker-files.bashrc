#!/usr/bin/env bash

__main() {
  unset main

  declare home="${HOME=.}"
  declare xdg_config_home="${XDG_CONFIG_HOME="${home}/.config"}"

  prepend_to_path_if_exists "${xdg_config_home}/boni/dockered-claude/bin"
}

__main "$@"
