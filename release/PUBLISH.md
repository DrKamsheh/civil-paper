# How to publish this release (owner steps — ~15 minutes)

This directory is a complete, self-contained public release: no thesis PDF, no
copyrighted code PDFs, no working-draft material, no private history.

1. **Create the public repository** (suggested name: `pt-slab-design-aids` or
   `ptaid`) under the appropriate account. Do NOT fork or push the private
   `civil-paper` history — start empty.
2. **HARD GATE — remove the private-repo link before pushing.** The web
   calculator's About modal ("code & paper") still points at the private
   `civil-paper` repository, because the public URL did not exist when this
   package was built. Replace `https://github.com/Kamsheh96/civil-paper` with
   the new public URL in BOTH `docs/index.template.html` AND
   `software/export_source_pdf.py` (its cover carries the same link), then
   regenerate the calculator and the source PDF, and re-checksum:
   ```bash
   python3 software/build_web.py
   python3 software/export_source_pdf.py    # if you distribute the source PDF
   sha256sum software/ptaid/data.json docs/index.html > SHA256SUMS
   ```
   In the same pass, set the real metadata in `CITATION.cff`: today's date in
   `date-released` (delete the placeholder comment) and the new public URL in a
   `repository-code:` line. CI enforces all of this — private URL gone,
   no "placeholder" text, repository-code present.
   Do not skip the re-checksum — CI verifies `SHA256SUMS` and will fail.
3. **Copy the contents of this `release/` directory to the new repo root**
   (including the hidden `.github/` folder and `.gitattributes`) and push to
   `main`. CI runs pytest, checksum verification AND a publication gate that
   fails if the private-repo URL is still present — a red first run means
   step 2 was skipped; it is enforcement, not a flake.
4. **Verify public access** from a logged-out browser / private window.
5. **Enable the repository in Zenodo FIRST** (Zenodo's documented GitHub
   workflow requires this before the release exists): log in to zenodo.org with
   the repo owner's GitHub account → GitHub tab → toggle the new repository ON.
6. **Tag**: `git tag v1.0.0 && git push --tags` and create a GitHub Release
   from the tag — Zenodo archives it and mints the DOI automatically.
7. **Backfill the DOI** into `CITATION.cff` (`doi:`) and the repo description,
   and publish that metadata correction explicitly as **`v1.0.1`** (Zenodo's
   reserved-DOI flow is documented for manual deposits, not the GitHub
   integration — the v1.0.1 route is the clean one).
8. **Update the paper**: in the private `civil-paper` repo, edit
   `paper/build_paper.py` — Data Availability Statement and Appendix A — to
   point at the new public URL + DOI (currently they point at the private
   repo), rebuild, and commit. Also update `docs/index.template.html`'s About
   link if the code link should point at the public repo.
9. Optional: keep GitHub Pages serving the calculator from wherever is
   convenient — the current https://kamsheh96.github.io/civil-paper/ deployment
   can stay, or Pages can be enabled on the new repo (`docs/` folder) and the
   paper QR/link updated accordingly.

Integrity: `SHA256SUMS` covers the two key artifacts (`software/ptaid/data.json`
and `docs/index.html`); verify with `sha256sum -c SHA256SUMS`.
