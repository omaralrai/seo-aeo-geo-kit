# Part one · Audit record

## Changes after version 1.3

The suite adds paired English and Arabic sentences for questions, answers and claims, the same weak page in both languages, addresses with Arabic words, language links and Arabic in redirected output.

## Version 1.3 verification scope

The suite adds cases for question headings, FAQ and price markup, claims, changed numbers, bounded crawling, generated profiles, recorded AI answers and Windows text encoding. Every update runs it on Linux and Windows. The macOS workflow is started by hand. Read the workflow results before relying on a platform.

## Version 1.2 verification scope

The suite adds regression cases for SVG titles, crawler-specific headers, effective robots.txt permissions, hidden answers, possible contradictions, profile mistakes, refused requests, repeated evidence and the demo pages. Phrase checks still cannot judge meaning. No product release or private account is certified.

## Version 1.1 verification scope

The local suite exercises login responses, private navigation, sitemap indexes, second-origin scripts, optional descriptions, combined failures, scoped answers and facts, CLI output and evidence tampering. Individual workflow results are recorded in GitHub Actions. No product release or private account is certified.

## Version 1.0 baseline verification

The supplied harness exercised local synthetic HTML and Chromium rendering for two linked URLs, one private probe, one missing resource, a permanent move, robots and XML sitemap. It accepted the healthy fixture and rejected a private success response and an indexing restriction. The decision checker accepted a synthetic complete record and rejected an expired waiver and missing rule. The first fixture lacked an explicit head. It was corrected and the suite rerun.

These tests cover selected behavior only. The profile requires adaptation. No live application, deployed environment, third-party report, real crawler visit, production rights choice or GitHub Actions execution is certified. Research limitations and resumption steps appear in research.md.

## Copy for each project release

- Record UTC date, revision, deployment ID, environment, auditor, baseline and rollback reference.
- Link the reviewed inventory, scope changes, fact ledger, applicable decisions and policy revision.
- Attach discovery-report.json, commands, tool versions, exit codes and redacted artifacts. Summarize counts by state and priority.
- For each finding record ID, affected template, expected and observed behavior, reproduction, impact, fix, retest and remaining risk.
- List authorized exceptions with expiry and mitigation. Link approval separately. Mark unknowns and pending human cards explicitly.
- Give separate verdicts for candidate, live deployment and delayed observations. Record the next check and owner. Leave verdict unresolved until evidence is available.
