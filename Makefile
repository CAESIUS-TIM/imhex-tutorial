IMHEX_BIN ?= imhex

.PHONY: samples labs check-samples check-labs check-patterns check-book check book serve clean

samples:
	python3 course-tools/gen_samples.py

labs:
	bash course-tools/build_labs.sh

check-samples: samples
	python3 course-tools/check_samples.py

check-labs: labs
	python3 course-tools/check_labs.py

check-patterns: labs
	IMHEX_BIN=$(IMHEX_BIN) python3 course-tools/check_patterns.py

check-book:
	mdbook test
	mdbook build
	python3 course-tools/link_check.py

check: check-samples check-labs check-patterns check-book

book:
	mdbook build

serve:
	mdbook serve --open

clean:
	rm -rf book target labs/build
