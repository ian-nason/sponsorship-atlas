#!/usr/bin/env Rscript
# Shared R runner for the sponsorship-atlas analyses.
# Usage: Rscript examples/atlas_runner.R <analysisN_*.sql>
# Env: DOL_DB / OFLC_DB point at local copies (recommended; the pinned HF
# URLs from manifest.json are the defaults and need the httpfs extension).

suppressMessages({ library(duckdb); library(jsonlite) })

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 1) stop("usage: Rscript atlas_runner.R <analysis sql file>")

here <- normalizePath(file.path(dirname(sub("--file=", "", grep("--file=",
        commandArgs(trailingOnly = FALSE), value = TRUE))), ".."))
manifest <- fromJSON(file.path(here, "manifest.json"))
dol  <- Sys.getenv("DOL_DB",  manifest$dependencies$`dol-visas`$attach_url)
oflc <- Sys.getenv("OFLC_DB", manifest$dependencies$`oflc-wages`$attach_url)

con <- dbConnect(duckdb())
if (grepl("^http", dol) || grepl("^http", oflc))
  dbExecute(con, "INSTALL httpfs; LOAD httpfs;")
dbExecute(con, sprintf("ATTACH '%s' AS dol (READ_ONLY)", dol))
dbExecute(con, sprintf("ATTACH '%s' AS oflc (READ_ONLY)", oflc))

split_stmts <- function(sql) {
  out <- c()
  for (raw in strsplit(sql, ";\n", fixed = TRUE)[[1]]) {
    lines <- Filter(function(l) !startsWith(trimws(l), "--"), strsplit(raw, "\n")[[1]])
    stmt <- trimws(paste(lines, collapse = "\n"))
    if (nzchar(stmt)) out <- c(out, stmt)
  }
  out
}
for (f in c("10_wage_comparison.sql", "20_perm_comparison.sql", "30_employer_views.sql"))
  for (stmt in split_stmts(paste(readLines(file.path(here, "recipes", f)), collapse = "\n")))
    dbExecute(con, stmt)

sql <- paste(readLines(file.path(here, "examples", args[1])), collapse = "\n")
for (stmt in split_stmts(sql)) {
  res <- tryCatch(dbGetQuery(con, stmt), error = function(e) { dbExecute(con, stmt); NULL })
  if (!is.null(res) && nrow(res) > 0) { print(res, row.names = FALSE); cat("\n") }
}
dbDisconnect(con, shutdown = TRUE)
