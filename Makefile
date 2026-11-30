SHELL := sh

.PHONY: help setup build up down logs restart ps config validate k8s-render k8s-apply k8s-delete sample

help:
	@printf '%s\n' \
	  'setup       Copy .env.example when .env is absent' \
	  'build       Build backend and frontend images' \
	  'up          Start the required local stack' \
	  'down        Stop the stack (preserve data)' \
	  'logs        Tail stack logs' \
	  'validate    Validate Compose and Kubernetes assets' \
	  'sample      Print the sample import payload' \
	  'k8s-render  Render Kubernetes files into build/k8s' \
	  'k8s-apply   Render and apply the Kubernetes stack' \
	  'k8s-delete  Delete namespace and all namespaced resources'

setup:
	@test -f .env || cp .env.example .env
	@echo 'Edit .env and replace development passwords and model API credentials.'

build:
	docker compose build

up: setup
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

restart:
	docker compose restart backend frontend

ps:
	docker compose ps

config:
	docker compose config --quiet

validate: config
	@command -v kubectl >/dev/null 2>&1 && kubectl apply --dry-run=client --validate=false -k k8s || echo 'kubectl unavailable; skipped Kubernetes client validation'

k8s-render:
	@test -n "$(POSTGRES_PASSWORD)" || (echo 'POSTGRES_PASSWORD is required' && exit 1)
	@test -n "$(SECRET_KEY)" || (echo 'SECRET_KEY is required' && exit 1)
	@test -n "$(BOOTSTRAP_ADMIN_EMAIL)" || (echo 'BOOTSTRAP_ADMIN_EMAIL is required' && exit 1)
	@test -n "$(BOOTSTRAP_ADMIN_PASSWORD)" || (echo 'BOOTSTRAP_ADMIN_PASSWORD is required' && exit 1)
	@mkdir -p build/k8s
	POSTGRES_PASSWORD='$(POSTGRES_PASSWORD)' DATABASE_URL='postgresql+asyncpg://knowledge:$(POSTGRES_PASSWORD)@postgres:5432/knowledge' OPENAI_API_KEY='$(OPENAI_API_KEY)' SECRET_KEY='$(SECRET_KEY)' BOOTSTRAP_ADMIN_PASSWORD='$(BOOTSTRAP_ADMIN_PASSWORD)' BOOTSTRAP_ADMIN_EMAIL='$(BOOTSTRAP_ADMIN_EMAIL)' envsubst < k8s/secrets.example.yaml > build/k8s/secrets.yaml
	@cp k8s/00-namespace.yaml k8s/01-configmaps.yaml k8s/10-postgres.yaml k8s/11-qdrant.yaml k8s/20-migration-job.yaml k8s/21-backend.yaml k8s/22-frontend.yaml k8s/30-ingress.yaml k8s/31-autoscaling.yaml k8s/32-disruption-budgets.yaml k8s/40-network-policies.yaml build/k8s/

k8s-apply: k8s-render
	kubectl apply -f build/k8s/00-namespace.yaml
	kubectl apply -f build/k8s/secrets.yaml -f build/k8s/01-configmaps.yaml
	kubectl apply -f build/k8s/10-postgres.yaml -f build/k8s/11-qdrant.yaml -f build/k8s/40-network-policies.yaml
	kubectl -n personal-knowledge-agent rollout status statefulset/postgres --timeout=300s
	kubectl -n personal-knowledge-agent rollout status statefulset/qdrant --timeout=300s
	kubectl -n personal-knowledge-agent delete job backend-migrations --ignore-not-found
	kubectl apply -f build/k8s/20-migration-job.yaml
	kubectl -n personal-knowledge-agent wait --for=condition=complete job/backend-migrations --timeout=300s
	kubectl apply -f build/k8s/21-backend.yaml -f build/k8s/22-frontend.yaml
	kubectl apply -f build/k8s/30-ingress.yaml -f build/k8s/31-autoscaling.yaml -f build/k8s/32-disruption-budgets.yaml

k8s-delete:
	kubectl delete namespace personal-knowledge-agent --ignore-not-found

sample:
	@cat sample-data/documents.json

