#!/usr/bin/env csh

if ( ! "${?HOME}" ) then
  if ( "${?path}" ) then
    set path = ( "${HOME}/.config/ai-agents/src/skills/planner/bin" ${path:q} )
  else
    set path = ( "${HOME}/.config/ai-agents/src/skills/planner/bin" )
  endif
  set path = ( "${HOME}/.config/ai-agents/bin" ${path:q} )
endif
