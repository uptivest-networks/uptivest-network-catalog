# UpTiVest Network Catalog

A small, automatically refreshed JSON catalog derived from the official
[`ethereum-lists/chains`](https://github.com/ethereum-lists/chains) repository.

## Published data

After the first successful GitHub Actions run, the catalog will be available at:

`https://raw.githubusercontent.com/uptivest-networks/uptivest-network-catalog/main/catalog/networks.json`

`networks.json` is a JSON array containing the original upstream chain objects.
The upstream object fields are preserved; the build does not invent or rewrite
network metadata.

## Automatic updates

The workflow downloads the upstream repository archive, extracts only
`_data/chains/*.json`, validates the files, and writes one compact JSON array.
It runs daily and can also be started manually from the **Actions** tab.

The workflow uses the repository's built-in `GITHUB_TOKEN`; no secret or API key
needs to be created.

## First run

1. Upload this starter package to the root of this repository, preserving folders.
2. Open **Actions**.
3. If GitHub asks, enable workflows for this repository.
4. Select **Update network catalog** and choose **Run workflow**.
5. After it succeeds, open `catalog/networks.json` or use the raw URL above.

## Upstream and licensing

The data is sourced from `ethereum-lists/chains` (MIT licensed). The build script
copies the upstream `LICENSE` into `UPSTREAM-LICENSE` on every successful build
so the upstream license notice accompanies the redistributed data.

This repository is an independent generated mirror. It is not affiliated with
or endorsed by the upstream maintainers.

## Important scope note

The upstream repository describes itself as an EVM-based chain registry. This
catalog therefore supplies EVM chain metadata; it does not replace UpTiVest's
non-EVM network evidence providers or namespace resolvers.
