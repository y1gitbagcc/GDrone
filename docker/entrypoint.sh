#!/bin/bash
# Without a display (server, CI) run under a virtual one, so the simulated cameras can still render.
if [ -z "${DISPLAY:-}" ] && ! { [ "$#" -eq 1 ] && [ "$1" = bash ]; }; then
    exec xvfb-run -a -s "-screen 0 1280x800x24" "$@"
fi
exec "$@"
