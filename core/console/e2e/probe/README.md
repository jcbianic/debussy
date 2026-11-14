# The probe: a fake extension for the e2e

An extension that does nothing but exercise what the model gives its console layer (ADR 0057): a package `debussy_probe` with its entry
points (the dist-info beside it, so that `PYTHONPATH=e2e/probe` makes it installed) and a console layer, `debussy_probe/console/`: a plugin
that gives a button drawn near the field being typed in, and a keyboard command that writes in it. The e2e declares `[extensions.probe]`.
It is not an extension of Debussy: it lives with the tests, and the core names nothing of it.
