# Codex, OpenAI's coding agent, from the latest release on GitHub,
# its package for the static musl build, which runs on any profile,
# checked against the SHA-256 digest that GitHub's API gives for the asset.
# The whole package is installed, at libexec/codex,
# since Codex refuses to start its app server
# without codex-package.json and the resources beside its executable:
# "this CLI has no complete local package".
# bin/codex is a start script, which runs Codex from the package,
# so that only codex goes on PATH.
# The version goes in version, so the launcher names the volume by it.
# latest-version prints the version this would install.
# The last stage holds only the tool's prefix,
# which the launcher copies into the tool's volume.
ARG BASE_IMAGE=dockered-claude-default:latest
FROM ${BASE_IMAGE} AS build

USER root
WORKDIR /opt/tools/codex
RUN : \
 && case "$(uname -m)" in \
    x86_64 | aarch64) target="$(uname -m)-unknown-linux-musl" ;; \
    *) echo "unsupported architecture: $(uname -m)" >&2; exit 1 ;; \
    esac \
 && tmp="$(mktemp -d)" \
 && curl -fsSL -o "${tmp}/release.json" \
    https://api.github.com/repos/openai/codex/releases/latest \
 # Release tags are named rust-vX.Y.Z.
 && version="$(jq -er '.tag_name | ltrimstr("rust-v")' "${tmp}/release.json")" \
 && if ! printf '%s\n' "${version}" | grep -Eqx '[0-9]+\.[0-9]+\.[0-9]+'; then \
      echo "unexpected version in the latest release: ${version}" >&2; exit 1; \
    fi \
 && name="codex-package-${target}.tar.gz" \
 && checksum="$(jq -er --arg name "${name}" \
    '.assets[] | select(.name == $name) | .digest | ltrimstr("sha256:")' \
    "${tmp}/release.json")" \
 && if ! printf '%s\n' "${checksum}" | grep -Eqx '[0-9a-f]{64}'; then \
      echo "no SHA-256 digest for ${name} in ${version}" >&2; exit 1; \
    fi \
 && curl -fsSL -o "${tmp}/${name}" \
    "https://github.com/openai/codex/releases/download/rust-v${version}/${name}" \
 && echo "${checksum}  ${tmp}/${name}" | sha256sum -c - \
 && mkdir -p libexec/codex \
 && tar -xzf "${tmp}/${name}" -C libexec/codex --no-same-owner \
 # The start script runs bin/codex in the package,
 # so the package must name it its entrypoint.
 && if ! jq -e --arg version "${version}" \
      '.version == $version and .entrypoint == "bin/codex"' \
      libexec/codex/codex-package.json >/dev/null; then \
      echo "unexpected codex-package.json in ${name}" >&2; exit 1; \
    fi \
 && printf '%s\n' "${version}" >version \
 && rm -rf "${tmp}" \
 && :
COPY bin/codex /tmp/codex-start
RUN : \
 && install -D -m 755 /tmp/codex-start bin/codex \
 && rm -f /tmp/codex-start \
 && tmp="$(mktemp -d)" \
 && HOME="${tmp}" bin/codex --version \
 && rm -rf "${tmp}" \
 && :

FROM scratch
COPY --from=build /opt/tools/codex /opt/tools/codex
