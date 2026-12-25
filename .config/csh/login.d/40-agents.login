#!/usr/bin/env csh

if ( "${?HOME}" ) then
  if ( "${?path}" ) then
    set path = ( "${HOME}/.config/boni/ai-agents/src/skills/planner/bin" ${path:q} )
  else
    set path = ( "${HOME}/.config/boni/ai-agents/src/skills/planner/bin" )
  endif
  set path = ( "${HOME}/.config/boni/ai-agents/src/skills/repo-chat/bin" ${path:q} )
  set path = ( "${HOME}/.config/boni/ai-agents/bin" ${path:q} )
endif
