#!/bin/bash
# Open Font Licence fonts used by overlay/ink.py (Google Fonts repo). Not committed; fetch once per machine.
cd "$(dirname "$0")" && mkdir -p fonts && cd fonts
for f in ofl/architectsdaughter/ArchitectsDaughter-Regular.ttf ofl/imfellenglishsc/IMFeENsc28P.ttf ofl/imfellenglish/IMFeENrm28P.ttf; do
  curl -sfLO "https://raw.githubusercontent.com/google/fonts/main/$f"; done
curl -sfL "https://raw.githubusercontent.com/google/fonts/main/ofl/oswald/Oswald%5Bwght%5D.ttf" -o Oswald.ttf
