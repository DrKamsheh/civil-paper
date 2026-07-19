# How to publish this release (owner steps — ~15 minutes)

This directory is a complete, self-contained public release: no thesis PDF, no
copyrighted code PDFs, no working-draft material, no private history.

1. **Create the public repository** (suggested name: `pt-slab-design-aids` or
   `ptaid`) under the appropriate account. Do NOT fork or push the private
   `civil-paper` history — start empty.
2. **HARD GATE — remove the private-repo link before pushing.** The web
   calculator's About modal ("code & paper") still points at the private
   `civil-paper` repository, because the public URL did not exist when this
   package was built. In `docs/index.template.html`, replace
   `https://github.com/Kamsheh96/civil-paper` with the new public URL, then
   regenerate and re-checksum:
   ```bash
   python3 software/build_web.py
   sha256sum software/ptaid/data.json docs/index.html > SHA256SUMS
   ```
   Do not skip the re-checksum — CI verifies `SHA256SUMS` and will fail.
3. **Copy the contents of this `release/` directory to the new repo root**
   (including the hidden `.github/` folder and `.gitattributes`) and push to
   `main`. CI (pytest + checksum verification) should go green on the first
   push.
4. **Verify public access** from a logged-out browser / private window.
5. **Tag** the release: `git tag v1.0.0 && git push --tags`, then create a
   GitHub Release from the tag.
6. **Zenodo DOI**: log in to zenodo.org with the repo owner's GitHub account →
   GitHub tab → toggle the new repository ON → re-publish the GitHub Release
   (or create v1.0.1) so Zenodo archives it and mints a DOI.
7. **Backfill the metadata**: put the DOI and repository URL into
   `CITATION.cff` (`doi:` and `repository-code:`) and the repo description.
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
