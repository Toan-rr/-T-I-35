.PHONY: install test cov mypy mutation bench figures serve lean all
install:
	pip install -r requirements.txt
test:
	pytest
cov:
	pytest --cov --cov-report=term --cov-fail-under=85
mypy:
	mypy
mutation:
	HYPOTHESIS_PROFILE=mutation mutmut run --max-children 2; mutmut results
bench:
	python bench/run_experiments.py
figures:
	python bench/make_figures.py
serve:
	uvicorn logicsynth_api.app:app --port 8000
lean:
	cd lean && lake build
all: mypy cov bench figures
demo:   # ban demo tinh chay bang Pyodide (khong can may chu)
	rm -rf dist/demo && mkdir -p dist/demo/py/logicsynth dist/demo/py/logicsynth_api
	cp web/index.html dist/demo/ && cp logicsynth/*.py dist/demo/py/logicsynth/ && rm dist/demo/py/logicsynth/cli.py
	cp logicsynth_api/__init__.py logicsynth_api/handlers.py dist/demo/py/logicsynth_api/
