# Changelog

All notable changes to this project are listed here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project follows
[Semantic Versioning](https://semver.org/). Before 1.0.0, minor versions may contain
breaking changes.

## [Unreleased]

## [0.1.0] - 2026-12-30

First version, based on version 0.1.0 of the
[protocol specification](https://github.com/ArcaneDiver/moonboard-protocol).

### Added

- `MoonBoard`, a client that connects to a controller, shows holds and paces frames.
- `discover`, which lists the controllers nearby.
- `encode_frame`, `decode_frame` and `split_frame`, for using the protocol without
  Bluetooth.

[Unreleased]: https://github.com/ArcaneDiver/moonboard-ble-python/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ArcaneDiver/moonboard-ble-python/releases/tag/v0.1.0
