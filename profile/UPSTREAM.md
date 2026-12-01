# Original renderer and assets

Animation source: [lohithadamisetti123/lohithadamisetti123](https://github.com/lohithadamisetti123/lohithadamisetti123).

Pinned upstream commit: `c32b16cd48a524786278279dbec0b95f8cedad03`.

- `upstream_render.py` preserves the original `profile/render.py` as a reference for regression checks.
- `render.py` adapts that renderer's data inputs and personal content. Original CSS and SMIL animation fragments, durations and easing remain in place. It does not download or execute upstream changes during scheduled refreshes.
- The four WOFF files in `fonts/` come from that revision. Bricolage Grotesque and Fragment Mono are distributed under the accompanying SIL Open Font Licenses, sourced from their Google Fonts directories.
- `icons.json` starts with the original icon paths. Flutter, Dart, Firebase, Django, Figma, Codeforces, YouTube and Facebook paths were added from the official [Simple Icons repository](https://github.com/simple-icons/simple-icons), distributed under CC0. LinkedIn uses its official Simple Icons path from tag `13.0.0`. A custom globe represents portfolio and other website links; unknown destinations never borrow GitHub branding.
- `live_data.py`, `build.py`, configuration and the workflow supply Azrul's live profile information, pagination, safe rendering, and hourly refreshes.

Content changes necessarily change the generated geometry and data-dependent animation steps. The same animation implementation is retained; this does not mean displaying the original author's avatar, metrics, projects or coding scores.
