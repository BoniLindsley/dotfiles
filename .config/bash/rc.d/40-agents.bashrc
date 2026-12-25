#!/usr/bin/env bash

prepend_to_path_if_exists "${HOME?}/.config/boni/ai-agents/src/skills/planner/bin"
prepend_to_path_if_exists "${HOME?}/.config/boni/ai-agents/src/skills/repo-chat/bin"
prepend_to_path_if_exists "${HOME?}/.config/boni/ai-agents/bin"
