# qr.shklr.org

Static short-link redirector for Vet 2 Vet, hosted on GitHub Pages.

`links.json` is the single source of truth, mapping each code to a public target URL and a short public label. Everything in this repository is public.

## Add a link

Requires Python 3. First update your local copy with `git pull`, then run:

```sh
python3 links.py add "https://example.com/document.pdf" "Short public label"
```

This generates a random, unused four-character uppercase code and writes the static pages. Codes never use the look-alike characters 0, O, 1, I, or L. Encode the printed uppercase URL exactly as shown, with no trailing slash, for example `HTTPS://QR.SHKLR.ORG/ABCD`. Lowercase and mixed-case codes redirect through the fallback page.

Publish the change:

```sh
git add .
git commit -m "Add short link"
git push origin main
```

The hosted site may take a minute or two to update. Open the short link and confirm it works before printing.

To regenerate the static pages after changing a label in `links.json`, run `python3 links.py build`.

## Permanent codes

**Never delete or reassign a code, especially after it has been printed.** Printed QR codes cannot be recalled. If a destination moves, keep the original file available at its existing URL. The script checks committed history and refuses to build if a code was deleted or reassigned.

## Redirects and privacy

Each code page redirects immediately and shows a direct link if the redirect does not happen. Unknown codes show a "code not found" page. The service has no analytics. Codes are not access control: anyone can read this public repository, so only link to public content.

## License

- Code: [PolyForm Noncommercial License 1.0.0](LICENSE).
- Documentation: [CC BY-NC-SA 4.0](LICENSE-ASSETS).
- See [NOTICE](NOTICE).
