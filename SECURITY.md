# Security policy

Report vulnerabilities privately through [GitHub security advisories][report], not in a
public issue. Fixes are released for the latest version only.

The MoonBoard protocol has no authentication or encryption: anyone in radio range can
control a wall. That is a property of the hardware, described in the
[specification][spec], and not a vulnerability of this library.

[report]: https://github.com/ArcaneDiver/moonboard-ble-python/security/advisories/new
[spec]: https://github.com/ArcaneDiver/moonboard-protocol/blob/main/SPEC.md#9-security-considerations
