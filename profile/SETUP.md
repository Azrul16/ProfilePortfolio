# Animated profile README

The cards now use the original renderer from [Lohitha Damisetti's profile](https://github.com/lohithadamisetti123/lohithadamisetti123), adapted to live GitHub data for `Azrul16`. See [UPSTREAM.md](UPSTREAM.md) for the exact source revision. The portrait assembly, typing, chat, orbiting stack, 3D charts, streak flame, contribution crane, trophies, achievement flips, programming tiles, project shine, buttons and footer retain the original animation code. Tests compare all 44 original animation fragments verbatim. Text length, available achievements, icon counts and contribution data affect what those animations display.

## Automatic updates

Once these files are pushed to the default branch, the included GitHub Action refreshes at minutes 3, 18, 33 and 48 of every hour (UTC). GitHub can delay scheduled jobs; profile edits do not trigger an immediate workflow run. Use **Actions → Refresh profile cards → Run workflow** for an immediate refresh. Every push to `main` or `master` triggers a refresh, including ordinary commits. Bot commits made with the built-in workflow token do not trigger another run. GitHub contribution processing can lag behind the push, so scheduled runs fetch the updated totals later. An authenticated `repository_dispatch` event with type `profile-updated` is supported for external integrations.

Each refresh reads your current GitHub display name, bio, avatar, location, website, public email and social links. It also refreshes followers, repository stars, contributions, streaks, language statistics, achievements and your linked Codeforces account. Your GitHub avatar replaces the previously embedded local photo so avatar changes appear automatically.

Featured projects follow the highlighted case studies on [azrul.is-a.dev](https://azrul.is-a.dev), configured by `portfolio_url`. Every refresh reads their current order, titles, summaries, technology labels and GitHub links. Carousel copies are deduplicated; the site's More Projects gallery is excluded. All selected case studies receive cards, rather than being limited to four. Changing the portfolio highlights changes these cards on the next refresh. GitHub still supplies each repository's current language and metadata. If the portfolio cannot be fetched or its markup changes so projects cannot be detected, generation stops and retains the previous cards.

The Codeforces section displays its logo and handle prominently and links directly to your profile, while keeping the original animated statistic tiles. To override the portfolio selection, set a nonempty `projects` list. To return to GitHub pins or recently pushed repositories, remove `portfolio_url` and leave `projects` empty. Optional `project_features` can customize titles, fallback summaries and icons for manually selected repositories.

Codeforces metrics come from its official public API for the configured handle: `user.info` supplies rating, peak rating and ranks; `user.rating` supplies the number of rated contests; paginated `user.status` supplies unique accepted problems. Repeated accepted submissions count once per contest/problem index (or problemset/index for non-contest problems), and wrong or pending verdicts do not count. Only publicly accessible submissions are included. Requests are spaced at least two seconds apart, with retries for API call-limit errors. An unrated account shows no rating and zero rated contests; an API failure shows unavailable values instead of partial or invented counts. These are snapshots refreshed by the workflow, not a live browser connection.

GitHub does not expose your preferred job title or a structured skills list. Edit `roles` and `rings` in `profile/config.json` for those. A nonempty GitHub bio supplies the typing text and chat introduction; `fallback_bio` and `roles` apply when the GitHub bio is empty. Contact links under `extra_links` were taken from your existing public profile README. Live GitHub contact fields take precedence over these fallback links. Edit the fallback links in configuration when changing contacts that are only listed in your README.

## Run locally

```sh
python -m pip install -r profile/requirements.txt
python profile/render.py
python -m unittest discover -s profile -p test_profile.py -v
```

The renderer uses `GITHUB_TOKEN` or `GH_TOKEN`, or your existing `gh auth login` session. It never writes the token into cards or prints it. The workflow uses GitHub's built-in token; no personal token is required for the public data shown here.

With authentication, language statistics aggregate code bytes across all public, non-fork repositories, with pagination. Commit counts cover the contribution calendar period. The profile score and trophy ranks are the original renderer's calculated indicators, rather than official GitHub awards. Achievement badges are detected from your public GitHub achievements page.

Without authentication, local runs use GitHub's public contribution calendar and public commit/issue searches. Languages then count primary repository languages, explicitly labeled on the card; the stats card shows repository count in place of the authenticated contributed-repository metric. Unauthenticated GitHub limits are lower. A failed GitHub request stops generation, and rendering or validation failures leave the previous output in place. If Codeforces is unavailable, its tiles show unavailable values rather than invented scores.

## Put it on your profile

This checkout's remote is `Azrul16/ProfilePortfolio`. To display the README on your GitHub profile, copy `README.md`, `profile/`, `.gitignore` and `.github/workflows/profile-cards.yml` into your public `Azrul16/Azrul16` repository and push them to its default branch. Run the workflow once to verify the bot can commit. Repository rules must allow its push; scheduled workflows also depend on GitHub Actions remaining enabled. The files and workflow are prepared locally; creating them here does not activate automation on the remote repository.

The cards are self-contained SVG files with embedded fonts and avatar. The profile-view badge uses Komarev. Rendering happens in a temporary directory and all SVGs and README image references are validated before replacing the generated files.
