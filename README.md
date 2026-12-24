# Graeme L. Hickey's GitHub Pages

[Graeme L. Hickey’s website](https://graemeleehickey.github.io/) features R packages for clinical biostatistics, CRAN download counts, and an interactive example of Bayesian borrowing.

[GitHub Actions](.github/workflows/pages.yml) refreshes the counts and publishes the site daily and when you push to `main`.

## Build locally

You’ll need Quarto, Python 3, and R with `knitr`, `rmarkdown`, and `jsonlite`. Run these commands from the repository root, then open `_site/index.html`.

```sh
python3 downloads/refresh.py --cached
quarto render
```

To update the [saved counts](downloads/monthly-counts.csv) from [CRANlogs](https://cranlogs.r-pkg.org/) using `curl`, omit `--cached`.
