.PHONY: sync run task test

sync:
	uv sync

run:
	uv run pac1 run

task:
	@if [ -z "$(TASKS)" ]; then echo "usage: make task TASKS='t01 t03'"; exit 1; fi
	uv run pac1 run $(TASKS)

test:
	uv run pytest -q
