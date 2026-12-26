# Diva’s 2011 working copy

This branch preserves unfinished work from the original Subversion checkout.
It starts at [r265](https://github.com/cmlenz/diva/commit/0667547f6f981a9c7186b566b9e1554072db20ef),
the last committed revision. The commits that follow group the recovered edits
by topic. See [main](https://github.com/cmlenz/diva) for the published source
and the original project documentation.

## What changed

- [Scratchpad](examples/scratchpad/) switched from CouchDB to a
  [Whoosh index](examples/scratchpad/scratchpad/search.py) for storing and
  searching snippets. The local README mentions SQLite, but the code uses Whoosh.
  The experiment added language filters and an unfinished inline editor, and
  removed comments.
- [Divan](examples/divan/) added a [tracking pixel](examples/divan/divan/tracking.py)
  and a [statistics page](examples/divan/divan/templates/statistics.html)
  for the previous 30 days. The [AtomPub logging patch](examples/divan/logging.diff)
  remains a separate file.
- [Diva](diva/http.py) raised the minimum WebOb version to 1.0 and stopped
  adding its own quotation marks around ETags.

The recovered files retain their original contents. The Scratchpad ignore rules
were translated from Subversion to Git. Local databases, indexes, caches and
installed packages are excluded.

This is unmaintained Python 2 code with development settings. Divan’s tracking
prototype records visitor IP addresses and browser details. Do not deploy it.

[BSD license](COPYING)
