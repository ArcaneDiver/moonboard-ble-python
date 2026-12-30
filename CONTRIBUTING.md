# Contributing

Bug reports, fixes and reports from real walls are all welcome. For a new feature, open an
issue first.

If the behaviour of a *controller* differs from the documentation, report it in the
[protocol repository](https://github.com/ArcaneDiver/moonboard-protocol/issues). The
specification comes first, and the libraries follow it.

## Development

You need [uv](https://docs.astral.sh/uv/). You do not need a MoonBoard.

```console
git clone --recurse-submodules https://github.com/ArcaneDiver/moonboard-ble-python
cd moonboard-ble-python
uv sync                    # create the environment
uv run pytest --cov        # run the tests
uv run mypy                # check the types
uv run ruff check --fix    # lint
uv run ruff format         # format
uv run pdoc moonboard_ble  # preview the API reference
```

`uvx pre-commit install` runs the quick checks before every commit.

Coverage must stay at 100%.

The specification is a git submodule in `spec/`, and its test vectors are part of the tests.
If that directory is empty, run `git submodule update --init`. To move to a new version:

```console
git -C spec fetch --tags
git -C spec checkout vX.Y.Z
git add spec
```

## Pull requests

- Add tests that fail without your change.
- Add a line under *Unreleased* in `CHANGELOG.md` if users will notice the change.
- If you tried it on a real wall, say which controller you used.

By contributing you agree to license your work under the [MIT license](LICENSE) and to
follow the [code of conduct](CODE_OF_CONDUCT.md).

## Release

1. Run `uv version X.Y.Z`, move the *Unreleased* entries of the changelog under the new
   version, and merge that change.
2. Tag the merge commit `vX.Y.Z` and push the tag.
3. Approve the `pypi` deployment in GitHub Actions.

The release workflow publishes with [trusted publishing][trusted], so there is no token to
store. It needs a one-time setup:

- on PyPI, a publisher for this repository with workflow `release.yml` and environment
  `pypi`. Before the first release, add it as a [pending publisher][pending];
- on GitHub, an environment named `pypi` with a required reviewer, and Pages set to deploy
  from GitHub Actions. The `github-pages` environment has to allow tags named `v*`.

[pending]: https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/
[trusted]: https://docs.pypi.org/trusted-publishers/
