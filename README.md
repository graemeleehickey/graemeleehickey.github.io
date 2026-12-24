# Graeme L. Hickey’s GitHub Pages site

The site highlights R packages for clinical biostatistics and includes a worked Bayesian borrowing example. The package downloads section covers seven packages using records from the RStudio CRAN mirror via [CRANlogs](https://cranlogs.r-pkg.org/).

The local build requires Python 3, curl, Quarto, and R with the knitr, rmarkdown, and jsonlite packages. Run `python3 downloads/refresh.py --cached` followed by `quarto render`, then open `_site/index.html`. Omit `--cached` to fetch current data and update `downloads/monthly-counts.csv`. The chart and table use the same monthly aggregation, with the final row covering the current reporting month to date when it is incomplete.

GitHub Actions rebuilds and publishes the site daily at 10:37 UTC, on pushes to `main`, and on manual runs of the **Publish GitHub Pages** workflow. It commits the input data when the counts or reporting date change, preserving a record of the data used and keeping the repository active during normal refreshes. These automated commits do not trigger another build. If the CRANlogs request fails, the last successful build remains online.
