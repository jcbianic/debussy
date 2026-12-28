# What the CI runs, on your machine. The steps are Debussy's own (`debussy test`, core/cli/debussy_cli/checkout.py), side by side as it holds them.
.PHONY: help ci ci-full
help: ## what there is to run
	@grep -E '^[a-z-]+: ##' $(MAKEFILE_LIST) | sed 's/: ## /\t/' | expand -t 10

ci: ## the fast track: the check a pull request must pass
	cd core && uv run debussy test --fast

ci-full: ## the full track: the slow tests, the coverage and the end-to-end run besides (Playwright's browsers needed)
	cd core && uv run debussy test
