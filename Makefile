# Run from the plugin folder. Standard library tests, then the platform's own validator.
.PHONY: check test validate

check: test validate

test:
	python3 hooks/tests/run_tests.py

validate:
	@if command -v claude >/dev/null 2>&1; then claude plugin validate --strict . && echo "plugin validate: passed"; \
	else echo "plugin validate: skipped (claude not on PATH)"; fi
