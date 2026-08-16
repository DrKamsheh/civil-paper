# How to publish this release (owner steps — ~15 minutes)

This directory is a complete, self-contained public release: no thesis PDF, no
copyrighted code PDFs, no working-draft material, no private history.

Three ways to publish it, all leaving the paper with a citable DOI:

- **Route A** — public GitHub repository, Zenodo archives a tagged release.
- **Route B** — repo stays private, zip deposited to Zenodo via a reserved DOI.
- **Route C** — repo stays private, archived on OSF (osf.io) as a **registration**.

A/B keep the working repo private except where noted; all three keep the thesis PDF
and copyrighted `/codes` out of the published archive. Pick by where you want the
record to live: Zenodo freezes files on publication and gives you a concept DOI that
always resolves to the latest version; OSF needs a *registration* to freeze anything,
and has no concept-DOI equivalent.

---

## Route B — manual Zenodo zip deposit (repo stays private)  ← recommended when keeping the repo private

The archive `ptaid-v1.0.0.zip` is built from this directory
(`cd release && zip -r ../ptaid-v1.0.0.zip . -x '*/__pycache__/*' '*/.pytest_cache/*'`)
and is self-contained: `sha256sum -c SHA256SUMS` and the test suite pass from a
fresh extraction.

1. **Reserve the DOI first.** Log in to zenodo.org → *New upload* → *Reserve DOI*.
   Zenodo's reserved-DOI flow is the clean one for manual deposits: you get the
   final DOI before publishing, so you can bake it in and avoid a v1.0.1 backfill.
2. **HARD GATE — swap the private-repo link for the Zenodo landing page** (there is
   no public GitHub URL in this route). In `docs/index.template.html` AND
   `software/export_source_pdf.py`, replace `https://github.com/DrKamsheh/civil-paper`
   with the reserved Zenodo record URL (`https://doi.org/<reserved-DOI>`); in
   `CITATION.cff` set `doi: <reserved-DOI>` AND `url: <Zenodo record URL>` and
   the real `date-released` (delete the placeholder comment). Do **not** set
   `repository-code` to the DOI — that CFF field means a source-code repository
   URL; a Zenodo-only deposit uses `doi:` + `url:` instead. Then regenerate and
   re-checksum:
   ```bash
   python3 software/build_web.py
   python3 software/export_source_pdf.py
   sha256sum software/ptaid/data.json docs/index.html > SHA256SUMS
   ```
   Then run the **local release gate** (a manual zip deposit fires no CI, so run
   it by hand — it enforces the same private-URL / CITATION / checksum checks the
   CI gate does, and is route-aware):
   ```bash
   python3 verify_release.py        # must print "RELEASE GATE PASSED"
   PYTHONPATH="$PWD/software" python -m pytest software/tests -q
   ```
3. **Rebuild the zip flat** (contents at the archive root, matching the verify
   command) and verify it standalone:
   ```bash
   cd release && zip -r ../ptaid-v1.0.0.zip . -x '*/__pycache__/*' '*/.pytest_cache/*'
   # in a fresh temp dir — flat extraction, no wrapper folder:
   rm -rf /tmp/verify && unzip -q ../ptaid-v1.0.0.zip -d /tmp/verify && cd /tmp/verify
   python3 verify_release.py
   sha256sum -c SHA256SUMS && PYTHONPATH="$PWD/software" python -m pytest software/tests -q
   ```
4. **Upload and publish** the zip to the reserved Zenodo record; set the authors,
   title, `Software` type, MIT license, and version `1.0.0`. Publishing mints the
   DOI you reserved.
5. **Update the paper** (private `civil-paper` repo): point the Data Availability
   Statement + Appendix A in `paper/build_paper.py` at the Zenodo DOI (not a GitHub
   URL), rebuild, commit.
6. GitHub Pages: the calculator can keep serving from the existing private-repo
   Pages deployment (Pages can be public even while the repo is private), or be
   hosted anywhere convenient — update the paper QR/link accordingly.

Note: Route B publishes the *code archive* openly on Zenodo; only the GitHub
*repository* stays private. The Data Availability Statement is satisfied by the
Zenodo DOI, so it can honestly say "openly available" once the deposit is live.

---

## Route C — OSF (osf.io), repo stays private

OSF has one trap that Zenodo does not: an OSF **project** is a living workspace, so
its files stay editable after you mint a project DOI. A fixed identifier over
mutable content is the wrong anchor for a paper — a reader cannot tell which state
produced the published numbers. OSF's answer is a **registration**: "a frozen
version of your project that can never be edited or deleted", and public
registrations get their own DOI automatically.

So: upload to a project, then **register it**, and cite the registration DOI.

1. Create an OSF project, keep it private for now.
2. **Reserve nothing** — unlike Zenodo there is no pre-publication DOI to bake in,
   so the private-URL swap (step 2 of the other routes) has to point somewhere that
   will exist. Use the OSF project URL (`https://osf.io/<id>/`), which is stable and
   is created before you make anything public.
   Apply it in `docs/index.template.html`, `software/export_source_pdf.py` and
   `CITATION.cff` (`url:`), then regenerate and re-checksum:
   ```bash
   python3 software/build_web.py
   python3 software/export_source_pdf.py
   sha256sum software/ptaid/data.json docs/index.html > SHA256SUMS
   python3 verify_release.py        # must print "RELEASE GATE PASSED"
   ```
3. Upload the release contents (or the flat zip) to the project's OSF Storage.
4. Make the project public, then **Register** it (Registrations → New registration,
   e.g. "Open-Ended Registration"). The registration freezes the files and is issued
   its own DOI.
5. Put the **registration** DOI in `CITATION.cff` (`doi:`) and in the paper's Data
   Availability Statement and Appendix A. Cite the registration, not the project.
6. For a later version, register the project again — each registration is a separate
   frozen snapshot with its own DOI, so keep the paper pointing at the one whose
   files produced its numbers.

Caveats worth knowing: a registration cannot be edited or deleted, only *withdrawn*,
which leaves a tombstone retaining the title, contributors and DOI. And unlike
Zenodo's concept DOI there is no parent identifier that auto-resolves to the newest
version, so if you expect to publish updates, say in the paper which snapshot it
describes and link the project page for the current one.

---

## Route A — public GitHub repository + Zenodo GitHub integration

1. **Create the public repository** (suggested name: `pt-slab-design-aids` or
   `ptaid`) under the appropriate account. Do NOT fork or push the private
   `civil-paper` history — start empty.
2. **HARD GATE — remove the private-repo link before pushing.** The web
   calculator's About modal ("code & paper") still points at the private
   `civil-paper` repository, because the public URL did not exist when this
   package was built. Replace `https://github.com/DrKamsheh/civil-paper` with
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
   convenient — the current https://drkamsheh.github.io/civil-paper/ deployment
   can stay, or Pages can be enabled on the new repo (`docs/` folder) and the
   paper QR/link updated accordingly.

Integrity: `SHA256SUMS` covers the two key artifacts (`software/ptaid/data.json`
and `docs/index.html`); verify with `sha256sum -c SHA256SUMS`.
