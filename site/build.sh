#!/bin/sh
# Builds the website in docs/: the explainer (home.html), the visualizer and the explorer with the example specs, and the other pages.
set -e
cd "$(dirname "$0")/.."
mkdir -p docs/viz docs/explore docs/increments docs/game docs/grammar
touch docs/.nojekyll                                   # GitHub Pages: serve the files as they are
cp site/home.html docs/index.html
# (1: a spec in it has a mistake, and the room booking has one on purpose: an AI judged that a rule does not hold)
python3 viz/fllviz.py examples/leave.fll examples/room-booking.fll examples/docking.fll examples/screen-parts.fll examples/pantry.fll self/fll.fll --home ../ -o docs/viz/index.html || [ $? -eq 1 ]
# the explorer: a map of any set of files; the same examples
python3 viz/explorer.py examples/docking.fll examples/room-booking.fll examples/leave.fll examples/screen-parts.fll examples/pantry.fll self/fll.fll -o docs/explore/index.html
python3 site/increments_build.py
# FLL next to its plain English, and the page to approve a story
python3 site/read_build.py
# the grammar page: stops when an example on it is not what the page says
python3 site/grammar_build.py
# the tutorial game: stops when fllc disagrees with what a level teaches
python3 site/game_build.py
