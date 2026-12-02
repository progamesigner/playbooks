#!/usr/bin/env python3
"""Download and extract the static /gatus binary from an OCI image on GHCR."""

import argparse
import json
import os
import tarfile
import tempfile
import urllib.request

INDEX_ACCEPT = (
    'application/vnd.oci.image.index.v1+json, '
    'application/vnd.docker.distribution.manifest.list.v2+json, '
    'application/vnd.oci.image.manifest.v1+json, '
    'application/vnd.docker.distribution.manifest.v2+json'
)
MANIFEST_ACCEPT = (
    'application/vnd.oci.image.manifest.v1+json, '
    'application/vnd.docker.distribution.manifest.v2+json'
)


def fetch_json(url: str, headers: dict[str, str] | None = None) -> dict:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def resolve_manifest(
    repo: str, version: str, arch: str, token: str
) -> tuple[str, dict]:
    target_arch = 'arm' if arch == 'armhf' else arch
    headers = {'Authorization': f'Bearer {token}', 'Accept': INDEX_ACCEPT}
    doc = fetch_json(f'https://ghcr.io/v2/{repo}/manifests/{version}', headers)

    if 'manifests' not in doc:
        return version, doc

    for entry in doc['manifests']:
        platform = entry.get('platform') or {}
        if platform.get('os') != 'linux' or platform.get('architecture') != target_arch:
            continue
        if target_arch == 'arm' and platform.get('variant') not in (None, 'v7'):
            continue
        digest = entry['digest']
        mf = fetch_json(
            f'https://ghcr.io/v2/{repo}/manifests/{digest}',
            {'Authorization': f'Bearer {token}', 'Accept': MANIFEST_ACCEPT},
        )
        return digest, mf

    raise SystemExit(f'No linux/{arch} manifest found for ghcr.io/{repo}:{version}')


def extract_binary(repo: str, manifest: dict, token: str, dest: str) -> None:
    layers = sorted(
        manifest.get('layers', []), key=lambda item: item.get('size', 0), reverse=True
    )
    headers = {'Authorization': f'Bearer {token}'}
    dest_dir = os.path.dirname(os.path.abspath(dest))

    for layer in layers:
        digest = layer['digest']
        url = f'https://ghcr.io/v2/{repo}/blobs/{digest}'
        req = urllib.request.Request(url, headers=headers)
        with tempfile.NamedTemporaryFile(delete=False) as tmp_tar:
            tmp_tar_path = tmp_tar.name
            with urllib.request.urlopen(req, timeout=120) as resp:
                while chunk := resp.read(1024 * 1024):
                    tmp_tar.write(chunk)
        try:
            with tarfile.open(tmp_tar_path, 'r:*') as tf:
                for member in tf.getmembers():
                    if member.name.lstrip('./') == 'gatus' and member.isfile():
                        src = tf.extractfile(member)
                        if src is None:
                            continue
                        with tempfile.NamedTemporaryFile(
                            dir=dest_dir, delete=False
                        ) as tmp_bin:
                            tmp_bin_path = tmp_bin.name
                            while chunk := src.read(1024 * 1024):
                                tmp_bin.write(chunk)
                        os.chmod(tmp_bin_path, 0o755)
                        os.replace(tmp_bin_path, dest)
                        return
        finally:
            if os.path.exists(tmp_tar_path):
                os.unlink(tmp_tar_path)

    raise SystemExit('No /gatus binary found in OCI image layers')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', required=True)
    parser.add_argument('--version', required=True)
    parser.add_argument('--arch', required=True)
    parser.add_argument('--dest', required=True)
    parser.add_argument('--state-file', required=True)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()

    token = fetch_json(f'https://ghcr.io/token?scope=repository:{args.repo}:pull')[
        'token'
    ]
    digest, manifest = resolve_manifest(args.repo, args.version, args.arch, token)

    current = ''
    if os.path.exists(args.state_file):
        with open(args.state_file, encoding='utf-8') as fh:
            current = fh.read().strip()

    if current == digest and os.path.exists(args.dest):
        print(f'UNCHANGED {digest}')
        return

    if args.check:
        print(f'WOULD_UPDATE {digest}')
        return

    extract_binary(args.repo, manifest, token, args.dest)
    state_dir = os.path.dirname(os.path.abspath(args.state_file))
    os.makedirs(state_dir, exist_ok=True)
    with open(args.state_file, 'w', encoding='utf-8') as fh:
        fh.write(f'{digest}\n')
    print(f'UPDATED {digest}')


if __name__ == '__main__':
    main()
