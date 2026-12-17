# Emscripten's SDK, emsdk, with its latest release installed and activated,
# so that emcc and vcpkg's wasm32-emscripten triplet can build for browsers.
# The version goes in version, so the launcher names the volume by it.
# latest-version prints the version this would install.
# The last stage holds only the tool's prefix,
# which the launcher copies into the tool's volume.
ARG BASE_IMAGE=dockered-claude-default:latest
FROM ${BASE_IMAGE} AS build

USER root
WORKDIR /opt/tools/emsdk
RUN : \
 && git clone --depth 1 https://github.com/emscripten-core/emsdk root \
 && root/emsdk install latest \
 # Writes root/.emscripten, which env names in EM_CONFIG,
 # with paths relative to its own directory.
 && root/emsdk activate latest \
 && rm -rf root/downloads root/.git \
 && emscripten=root/upstream/emscripten \
 && tr -d '"' <"${emscripten}/emscripten-version.txt" >version \
 && if ! grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+' version; then \
      echo "unexpected version: $(cat version)" >&2; exit 1; \
    fi \
 # Emscripten's scripts find their Python files relative to their own path,
 # so bin/ holds wrappers rather than symbolic links.
 && mkdir -p bin \
 && for name in emcc em++ emar emranlib emcmake emconfigure emmake \
      emrun embuilder emsize emstrip emnm em-config; do \
      [ -f "${emscripten}/${name}" ] || continue; \
      printf '#!/bin/sh\nexec /opt/tools/emsdk/%s/%s "$@"\n' \
        "${emscripten}" "${name}" >"bin/${name}"; \
      chmod 755 "bin/${name}"; \
    done \
 # Checked with the cache in a temporary directory,
 # since the run's cache is a persisted home path.
 && EM_CONFIG=/opt/tools/emsdk/root/.emscripten \
    EM_CACHE="$(mktemp -d)" \
    bin/emcc --version \
 && :

FROM scratch
COPY --from=build /opt/tools/emsdk /opt/tools/emsdk
