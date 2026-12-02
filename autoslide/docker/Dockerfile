# autoslide with its whole toolchain: minimal TeX Live (XeLaTeX), Graphviz,
# Poppler, RDKit, matplotlib, Fira fonts and the Phosphor icons.
#
# Built by the `autoslide` launcher (autoslide/launcher.py) with a copy of the
# package as build context:  <context>/autoslide/...

ARG PYTHON_IMAGE=python:3.12-slim-bookworm

# --- TeX Live: infrastructure only, plus exactly the packages autoslide uses --
FROM ${PYTHON_IMAGE} AS texlive
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl libfontconfig1 perl xz-utils \
 && rm -rf /var/lib/apt/lists/*
ARG CTAN_MIRROR=https://mirror.ctan.org/systems/texlive/tlnet
WORKDIR /tmp/install-tl
RUN curl -fsSL "$CTAN_MIRROR/install-tl-unx.tar.gz" | tar xz --strip-components=1 \
 && printf '%s\n' \
      "selected_scheme scheme-infraonly" \
      "TEXDIR /opt/texlive" \
      "TEXMFLOCAL /opt/texlive/texmf-local" \
      "TEXMFSYSVAR /opt/texlive/texmf-var" \
      "TEXMFSYSCONFIG /opt/texlive/texmf-config" \
      "TEXMFHOME ~/texmf" \
      "TEXMFVAR ~/.texlive/texmf-var" \
      "TEXMFCONFIG ~/.texlive/texmf-config" \
      "instopt_adjustpath 0" \
      "tlpdbopt_autobackup 0" \
      "tlpdbopt_install_docfiles 0" \
      "tlpdbopt_install_srcfiles 0" \
      > profile \
 && ./install-tl --profile profile --location "$CTAN_MIRROR" \
 && ln -s /opt/texlive/bin/*-linux /opt/texlive/bin/current
ENV PATH=/opt/texlive/bin/current:$PATH
RUN tlmgr install \
      collection-latex xetex latexmk pdfcrop \
      fontspec lm \
      beamer beamerposter translator \
      pgf tikzmark tcolorbox tikzfill \
      booktabs colortbl footmisc fancyvrb etoolbox xkeyval type1cm \
 && rm -rf /opt/texlive/tlpkg/backups /opt/texlive/texmf-var/web2c/*/*.log \
           /opt/texlive/tlpkg/texlive.tlpdb.main.* /opt/texlive/install-tl* \
# Only XeLaTeX (and pdfTeX, for pdfcrop) run: drop LuaTeX, its formats, and
# font files that only pdfTeX/dvips/METAFONT read.
 && cd /opt/texlive \
 && rm -rf texmf-var/web2c/luatex texmf-var/web2c/luahbtex \
           bin/*/luatex bin/*/luahbtex bin/*/xdvi-xaw \
           texmf-dist/fonts/afm texmf-dist/fonts/source

# --- Fonts (SIL OFL) and icons (MIT), pinned ---------------------------------
FROM ${PYTHON_IMAGE} AS assets
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && rm -rf /var/lib/apt/lists/*
ARG GOOGLE_FONTS_COMMIT=3be84ecb1cb6f259e6766badc72d86fcb28f5232
ARG PHOSPHOR_VERSION=2.1.1
RUN set -e; base="https://raw.githubusercontent.com/google/fonts/$GOOGLE_FONTS_COMMIT/ofl"; \
    mkdir -p /out/fonts /out/icons; \
    for style in Regular Italic Light LightItalic Medium MediumItalic SemiBold SemiBoldItalic Bold BoldItalic; do \
      curl -fsSL -o /out/fonts/FiraSans-$style.ttf "$base/firasans/FiraSans-$style.ttf"; \
    done; \
    for style in Regular Italic Light LightItalic Bold BoldItalic; do \
      curl -fsSL -o /out/fonts/FiraSansExtraCondensed-$style.ttf \
        "$base/firasansextracondensed/FiraSansExtraCondensed-$style.ttf"; \
    done; \
    for style in Regular Medium Bold; do \
      curl -fsSL -o /out/fonts/FiraMono-$style.ttf "$base/firamono/FiraMono-$style.ttf"; \
    done; \
    curl -fsSL -o /out/fonts/OFL.txt "$base/firasans/OFL.txt"; \
    curl -fsSL "https://registry.npmjs.org/@phosphor-icons/core/-/core-$PHOSPHOR_VERSION.tgz" \
      | tar xz -C /tmp; \
    mv /tmp/package/assets/light /out/icons/light; \
    mv /tmp/package/LICENSE /out/icons/LICENSE

# --- Runtime -------------------------------------------------------------------
FROM ${PYTHON_IMAGE}
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      fontconfig ghostscript graphviz libcairo2 perl poppler-utils \
 && rm -rf /var/lib/apt/lists/*

COPY --from=assets /out/fonts /usr/local/share/fonts/fira
COPY --from=assets /out/icons /opt/autoslide/icons
COPY --from=texlive /opt/texlive /opt/texlive
RUN fc-cache -f

ENV PATH=/opt/texlive/bin/current:$PATH \
    HOME=/tmp \
    MPLCONFIGDIR=/opt/autoslide/matplotlib \
    AUTOSLIDE_ICONS=/opt/autoslide/icons \
    AUTOSLIDE_EXTRA=/opt/extra \
    PYTHONPATH=/opt/autoslide:/opt/extra/lib/python3.12/site-packages \
    PYTHONDONTWRITEBYTECODE=1

COPY autoslide/docker/requirements.txt /opt/autoslide/requirements.txt
RUN pip install --no-cache-dir --root-user-action ignore -r /opt/autoslide/requirements.txt \
 && site=$(python -c "import sysconfig; print(sysconfig.get_paths()['purelib'])") \
 && find "$site" -depth -type d \( -name tests -o -name __pycache__ \) -exec rm -rf {} + \
 && rm -rf "$site"/matplotlib/mpl-data/sample_data \
 && pip freeze > /opt/autoslide/constraints.txt \
 && python -c "import matplotlib.pyplot" \
 && mkdir -p /opt/extra \
 && chmod 1777 /opt/extra /opt/autoslide/matplotlib

COPY autoslide /opt/autoslide/autoslide

WORKDIR /work
ENTRYPOINT ["python", "-m", "autoslide.cli"]
