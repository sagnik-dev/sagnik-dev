# Fix the missing GitHub profile images

## Why the images were missing

The README referenced `profile/stats.svg`, `profile/top-langs.svg`, and `profile/streak.svg`, but those files had not been generated/committed to the `main` branch. The contribution snake is published to a separate `output` branch, which is created only after the workflow runs successfully. Links written as `[image](URL)` are clickable links, not embedded images; Markdown images must use `![alt](URL)`.

## Install these files in `sagnik-dev/sagnik-dev`

Copy the contents of this package into the root of the profile repository, preserving paths:

- `README.md`
- `.github/workflows/update-profile.yml`
- `scripts/generate_profile.py`

Then commit and push to `main`.

## Enable Actions write permission

In the repository, open **Settings → Actions → General → Workflow permissions** and select **Read and write permissions**. Save.

The workflow has `contents: write` permission declared, but the repository setting must not block it.

## Run it once

Open **Actions → Update profile telemetry and contribution snake → Run workflow**. Wait for a successful run. It will:

1. Generate and commit `profile/stats.svg`, `profile/top-langs.svg`, and `profile/streak.svg` to `main`.
2. Generate `github-snake.svg` and `github-snake-dark.svg` and publish them to the `output` branch.

The README image references are already set to those exact locations. After the workflow completes, reload the profile page. GitHub's image cache can take a short while to refresh.

## What the cards mean

- **GitHub statistics:** public, non-fork repositories, combined stars/forks, and followers.
- **Most-used languages:** byte counts from language data for public, non-fork repositories. This is repository code volume, not a measure of proficiency.
- **Streak:** contribution totals for the last 365 days, current consecutive-day streak, and longest consecutive-day streak within that 365-day window. Dates are calculated for Asia/Kolkata.
- **Snake:** animated path over your public contribution grid.

No email address, education, experience, certifications, or selected-work section is included. The workflow uses the repository's built-in `GITHUB_TOKEN`; do not create or paste a personal access token.
