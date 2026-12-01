.PHONY: test dist publish clean

VERSION := $(shell sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)

test:
	python -m pytest tests/ -v

dist: clean
	uv build
	twine check dist/*

# Uploads the version in pyproject.toml to PyPI; refuses uncommitted changes
# so the release matches the repository.
publish: dist
	@git diff --quiet HEAD -- autoslide pyproject.toml README.md LICENSE || \
		(echo "Commit your changes before publishing."; exit 1)
	twine upload dist/*

clean:
	rm -rf dist build *.egg-info
