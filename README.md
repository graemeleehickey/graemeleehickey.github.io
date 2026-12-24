# Graeme L. Hickey’s GitHub Pages site

The site highlights R packages for clinical biostatistics and includes a worked Bayesian borrowing example. The package downloads section covers seven packages using records from the RStudio CRAN mirror via [CRANlogs](https://cranlogs.r-pkg.org/).

The local build requires Python 3, curl, Quarto, and R with the knitr, rmarkdown, and jsonlite packages. Run `python3 downloads/refresh.py` followed by `quarto render`, then open `_site/index.html`. The chart and table use the same monthly aggregation of daily counts.

GitHub Actions rebuilds and publishes the site daily at 10:37 UTC, on pushes to `main`, and on manual runs of the **Publish GitHub Pages** workflow. If the CRANlogs request fails, the last successful build remains online.
