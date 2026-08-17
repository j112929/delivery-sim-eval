.PHONY: test demo dashboard

test:
	python3 -m unittest discover -s tests -v

demo:
	python3 -m cli.main run --baseline baseline --candidate candidate --scenario-set core20 --seeds 2

dashboard:
	python3 -m cli.main dashboard
