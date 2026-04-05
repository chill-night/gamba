.DEFAULT_GOAL := help

local: ## build locally
	python3 -m src

build: ## build and start containers
	docker-compose up --build -d

logs: ## tail container logs
	docker-compose logs -f gamba

test: ## run unit tests
	pytest tests/ -v

shell: ## open shell inside running container
	docker-compose exec gamba /bin/bash

clean: ## stop and remove containers
	docker-compose down --rmi local --volumes --remove-orphans

help: ## show available commands
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'
