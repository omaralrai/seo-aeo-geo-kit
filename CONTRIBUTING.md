# Contributing

Corrections, reproducible failures, documentation improvements and framework adapters are welcome.

1. Describe the problem and affected rule or page. For provider behavior include the primary URL, access date and exact scope. Label experiments clearly.
2. Use your own wording. Submit only material you can share under MIT. Preserve required credits and identify third-party licenses.
3. For audit changes include passing and failing synthetic fixtures. For wording, add the English sentence and its Arabic match to the tables in tools/selftest.py. Follow the README setup and run the self-test. Record what you ran and any missing checks.
4. Open a pull request with the expected behavior, evidence, compatibility impact and test results. Keep real customer data, credentials and private reports out of issues and commits.

By submitting a contribution you agree to license your contribution under the repository’s MIT license.

## Releasing (maintainers)

One-time setup on PyPI: open [Publishing](https://pypi.org/manage/account/publishing/) and add a pending publisher with project `seo-aeo-geo-kit`, owner `omaralrai`, repository `seo-aeo-geo-kit`, workflow `publish.yml` and environment `pypi`. No password or token is stored in GitHub.

For each release, set the same version in pyproject.toml and tools/discovery.py, merge, run "Kit self-test on macOS" from the Actions tab, then publish a GitHub release with a matching tag such as `v1.3.0`. The workflow tests, builds and uploads it.
