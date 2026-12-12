SHELL := /usr/bin/env bash

TERRAFORM := ./scripts/terraform-cached

PROM_IP ?= 192.168.1.110

.PHONY: init fmt validate plan apply destroy-all deploy-all node-exporter-all prom-reconcile status

init:
	$(TERRAFORM) init

fmt:
	$(TERRAFORM) fmt -recursive

validate:
	$(TERRAFORM) validate

plan:
	$(TERRAFORM) plan

apply:
	$(TERRAFORM) apply -parallelism=1

destroy-all:
	$(TERRAFORM) destroy

status:
	@echo "==> Inventory services:"
	@./scripts/inventory_list.py || true

node-exporter-all:
	./scripts/deploy-node-exporter-all.sh

prom-reconcile:
	./scripts/reconcile-prometheus.sh $(PROM_IP)

deploy-all: apply node-exporter-all prom-reconcile
	@echo "==> deploy-all complete"