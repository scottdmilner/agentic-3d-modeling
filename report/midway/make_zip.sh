#!/bin/sh
# Bundle the Overleaf project: upload midway_overleaf.zip via New Project > Upload Project.
cd "$(dirname "$0")" && rm -f midway_overleaf.zip && \
zip -q midway_overleaf.zip main.tex refs.bib iclr2025_conference.sty iclr2025_conference.bst \
    math_commands.tex natbib.sty fancyhdr.sty figs/chamfer_alignment.pdf figs/failures.pdf \
    figs/renders.jpg figs/loop_example.jpg figs/blackberry.jpg figs/appendix_examples.jpg figs/failures_kind.pdf && echo "wrote $(pwd)/midway_overleaf.zip"
