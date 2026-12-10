# Kamali Shreenethra — Personal Portfolio

A static, responsive HTML/CSS/JavaScript portfolio. No npm, build tools, subscriptions, remote fonts or API keys required.

## Preview locally
Extract the ZIP. Double-click `index.html` to open it in a browser. For a local HTTP server, optionally run `python -m http.server 8000` from the folder and open `http://localhost:8000`.

## Publish free on GitHub Pages
1. Sign in to GitHub and create a public repository named `Kamalishreenethra.github.io` (if it exists already, review its contents before changing anything).
2. Upload the CONTENTS of this folder, not the folder itself, to the repository's root. Make sure `index.html`, `style.css`, `script.js`, `profile.html`, `favicon.svg` and `.nojekyll` are at the same level. Commit to `main`. If the uploader hides `.nojekyll`, create an empty file with that name in GitHub.
3. Open repository Settings → Pages. Under Build and deployment, choose Deploy from a branch, `main`, `/(root)`, then Save.
4. Once the Pages deployment succeeds, visit `https://kamalishreenethra.github.io/`. The repository's Pages settings show the actual published URL. If you used a repository called `portfolio` instead, the URL will ordinarily end in `/portfolio/`.
5. For future updates, edit the corresponding file and commit again. GitHub Pages publishes changes from the configured branch.

Official instructions: https://docs.github.com/en/pages/quickstart and https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

## Customize
- `index.html`: academic details, sections, visible project cards, skill labels and contact links.
- `style.css`: colors, responsiveness, layout and animation. Theme variables are at the top.
- `script.js`: project case-study text, filtering, theme persistence, mobile navigation and copy-email interaction.
- `profile.html`: printable factual profile (use Print / Save as PDF in the browser).
- `favicon.svg`: original K monogram icon.

## Before publishing
Verify your name, CGPA, college, achievement and public contact details. The email is intentionally visible as provided; remove or replace it in both HTML files and the copy-email code if you prefer privacy. Project labels are conservative: no implementation or measured results have been independently established. Replace concept artwork with actual screenshots once you have permission, add GitHub repository links and specific personal contributions, update statuses only when supported, and add certificates only after confirming their titles and issuers. No photo or original resume was available; the monogram and factual printable profile are used instead. The contact action opens your email client; there is no backend contact form or analytics. Clipboard access may be blocked on local files; use HTTPS deployment or copy manually. Check all links and test on phone and desktop before sharing.

## LexGuard integration
The portfolio includes a static LexGuard 2.0 browser demo at `lexguard/index.html` and a LexGuard 4.0 case study. GitHub Pages can host the static portfolio and v2 demo; it cannot run the FastAPI 4.0 backend. The complete LexGuard 4.0 source is at the project root. No live backend link is included because no deployment has been verified. Publish the portfolio separately and only after reviewing its content and links.
