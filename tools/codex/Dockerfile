# Codex, OpenAI's coding agent, from the latest release on GitHub,
# its static musl build, which runs on any profile,
# checked against the SHA-256 digest that GitHub's API gives for the asset.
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
 && name="codex-${target}.tar.gz" \
 && checksum="$(jq -er --arg name "${name}" \
    '.assets[] | select(.name == $name) | .digest | ltrimstr("sha256:")' \
    "${tmp}/release.json")" \
 && if ! printf '%s\n' "${checksum}" | grep -Eqx '[0-9a-f]{64}'; then \
      echo "no SHA-256 digest for ${name} in ${version}" >&2; exit 1; \
    fi \
 && curl -fsSL -o "${tmp}/${name}" \
    "https://github.com/openai/codex/releases/download/rust-v${version}/${name}" \
 && echo "${checksum}  ${tmp}/${name}" | sha256sum -c - \
 && tar -xzf "${tmp}/${name}" -C "${tmp}" "codex-${target}" \
 && install -D -m 755 "${tmp}/codex-${target}" bin/codex \
 && printf '%s\n' "${version}" >version \
 && HOME="${tmp}" bin/codex --version \
 && rm -rf "${tmp}" \
 && :

FROM scratch
COPY --from=build /opt/tools/codex /opt/tools/codex
